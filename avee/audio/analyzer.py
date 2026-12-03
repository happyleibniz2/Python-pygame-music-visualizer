"""Pure numpy audio analysis: log spectrum, smoothing, peaks, and beats."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from avee.util.mathx import exp_alpha


@dataclass(slots=True)
class AudioFrame:
    time: float = 0.0
    dt: float = 1.0 / 60.0
    playing: bool = False
    has_audio: bool = False
    bars: np.ndarray = field(default_factory=lambda: np.zeros(144, dtype=np.float32))
    raw_bars: np.ndarray = field(default_factory=lambda: np.zeros(144, dtype=np.float32))
    peaks: np.ndarray = field(default_factory=lambda: np.zeros(144, dtype=np.float32))
    waveform: np.ndarray = field(default_factory=lambda: np.zeros(256, dtype=np.float32))
    rms: float = 0.0
    bass: float = 0.0
    mid: float = 0.0
    treble: float = 0.0
    energy: float = 0.0
    beat: bool = False
    beat_strength: float = 0.0
    beat_phase: float = 0.0


@dataclass(slots=True)
class AnalyzerConfig:
    sample_rate: int = 44100
    fft_size: int = 2048
    bar_count: int = 144
    low_hz: float = 35.0
    high_hz: float = 17500.0
    smoothing: float = 0.82
    peak_hold: float = 0.28
    peak_fall: float = 0.85
    beat_sensitivity: float = 1.5
    beat_refractory: float = 0.12
    db_range: float = 65.0
    output_multiplier: float = 1.35
    a_weight: float = 0.0


class SpectrumAnalyzer:
    def __init__(self, config: AnalyzerConfig | None = None) -> None:
        self.config = config or AnalyzerConfig()
        self.pcm: np.ndarray | None = None
        self.sample_rate = self.config.sample_rate
        self._make_tables()
        n = self.config.bar_count
        self.smooth_bars = np.zeros(n, dtype=np.float32)
        self.peak_bars = np.zeros(n, dtype=np.float32)
        self.peak_timer = np.zeros(n, dtype=np.float32)
        self.prev_levels = np.zeros(n, dtype=np.float32)
        self.flux_history: list[float] = []
        self.energy = 0.0
        self.beat_strength = 0.0
        self.beat_phase = 0.0
        self.time = 0.0
        self.last_beat_time = -100.0
        self.frame = AudioFrame(
            bars=self.smooth_bars,
            raw_bars=np.zeros(n, dtype=np.float32),
            peaks=self.peak_bars,
        )

    def _make_tables(self) -> None:
        cfg = self.config
        cfg.fft_size = int(2 ** round(math.log2(max(256, cfg.fft_size))))
        self.window = np.hanning(cfg.fft_size).astype(np.float32)
        self.fft_size = cfg.fft_size
        edges = np.logspace(
            math.log10(max(1.0, cfg.low_hz)),
            math.log10(max(cfg.low_hz + 1.0, cfg.high_hz)),
            cfg.bar_count + 1,
        )
        self.edges = edges
        self._rebuild_bins(self.sample_rate)

    def _rebuild_bins(self, sample_rate: int) -> None:
        self.sample_rate = int(sample_rate)
        self.config.sample_rate = int(sample_rate)
        freqs = np.fft.rfftfreq(self.fft_size, d=1.0 / self.sample_rate)
        self.bin_lo = np.searchsorted(freqs, self.edges[:-1])
        self.bin_hi = np.searchsorted(freqs, self.edges[1:])
        self.bin_lo = np.clip(self.bin_lo, 0, len(freqs) - 1)
        self.bin_hi = np.clip(self.bin_hi, 0, len(freqs))
        centers = np.sqrt(self.edges[:-1] * self.edges[1:])
        # Mild, optional high-frequency tilt; 0 disables it.
        self.frequency_weight = np.clip((centers / 1000.0) ** self.config.a_weight, 0.05, 4.0)

    def set_track(self, mono_pcm: np.ndarray | None, sample_rate: int | None = None) -> None:
        if mono_pcm is not None:
            mono_pcm = np.asarray(mono_pcm, dtype=np.float32).reshape(-1)
        self.pcm = mono_pcm
        if sample_rate and sample_rate != self.sample_rate:
            self._rebuild_bins(sample_rate)
        self.reset()

    def reset(self) -> None:
        self.smooth_bars.fill(0.0)
        self.peak_bars.fill(0.0)
        self.peak_timer.fill(0.0)
        self.prev_levels.fill(0.0)
        self.flux_history.clear()
        self.energy = 0.0
        self.beat_strength = 0.0
        self.last_beat_time = -100.0

    def _chunk(self, position: float) -> np.ndarray:
        size = self.fft_size
        if self.pcm is None or len(self.pcm) == 0:
            return np.zeros(size, dtype=np.float32)
        center = int(position * self.sample_rate)
        start = center - size // 2
        end = start + size
        out = np.zeros(size, dtype=np.float32)
        src_start = max(0, start)
        src_end = min(len(self.pcm), end)
        if src_end > src_start:
            dst_start = src_start - start
            out[dst_start:dst_start + (src_end - src_start)] = self.pcm[src_start:src_end]
        return out

    def _levels(self, chunk: np.ndarray) -> tuple[np.ndarray, float]:
        cfg = self.config
        rms = float(np.sqrt(np.mean(chunk.astype(np.float64) ** 2))) if len(chunk) else 0.0
        spectrum = np.abs(np.fft.rfft(chunk * self.window)).astype(np.float32)
        spectrum /= max(1.0, self.fft_size * 0.5)
        values = np.empty(cfg.bar_count, dtype=np.float32)
        for i in range(cfg.bar_count):
            lo = int(self.bin_lo[i])
            hi = int(self.bin_hi[i])
            if hi > lo:
                values[i] = float(np.mean(spectrum[lo:hi]))
            else:
                values[i] = float(spectrum[min(lo, len(spectrum) - 1)])
        values *= self.frequency_weight
        db = 20.0 * np.log10(values + 1e-7)
        levels = np.clip((db + cfg.db_range) / cfg.db_range, 0.0, 1.0)
        levels = np.power(levels, 1.12) * cfg.output_multiplier
        return np.clip(levels, 0.0, 1.0).astype(np.float32), rms

    def _detect_beat(self, levels: np.ndarray, dt: float) -> bool:
        cfg = self.config
        bass_count = max(4, cfg.bar_count // 4)
        delta = np.maximum(levels[:bass_count] - self.prev_levels[:bass_count], 0.0)
        flux = float(np.sum(delta) / bass_count)
        self.prev_levels[:] = levels
        self.flux_history.append(flux)
        if len(self.flux_history) > 48:
            self.flux_history.pop(0)
        beat = False
        if len(self.flux_history) > 8:
            history = np.asarray(self.flux_history[:-1], dtype=np.float32)
            mean = float(np.mean(history))
            std = float(np.std(history))
            threshold = max(0.012, mean + cfg.beat_sensitivity * std)
            if flux > threshold and self.time - self.last_beat_time >= cfg.beat_refractory:
                beat = True
                self.last_beat_time = self.time
                strength = (flux - mean) / (4.0 * std + 0.025)
                self.beat_strength = max(self.beat_strength, min(1.0, max(0.25, strength)))
        if not beat:
            self.beat_strength *= math.exp(-5.5 * dt)
        self.beat_phase = (self.beat_phase + dt * 2.0) % 1.0
        return beat

    def _demo_levels(self, position: float) -> np.ndarray:
        n = self.config.bar_count
        xs = np.linspace(0.0, 1.0, n, dtype=np.float32)
        phase = position * 2.0
        values = (
            np.maximum(0.0, np.sin(xs * 9.0 + phase)) * 0.35
            + np.maximum(0.0, np.sin(xs * 31.0 - phase * 1.7)) * 0.18
            + np.maximum(0.0, np.sin(xs * 4.0 - phase * 0.7)) * 0.12
        )
        return np.clip(values, 0.0, 1.0).astype(np.float32)

    def update(self, position: float, dt: float, playing: bool = True) -> AudioFrame:
        dt = min(0.1, max(1.0 / 1000.0, float(dt)))
        self.time += dt
        has_audio = self.pcm is not None and len(self.pcm) > 0
        if has_audio and playing:
            chunk = self._chunk(position)
            levels, rms = self._levels(chunk)
            beat = self._detect_beat(levels, dt)
            waveform = self._waveform(chunk)
        elif has_audio:
            levels = np.zeros(self.config.bar_count, dtype=np.float32)
            rms = 0.0
            beat = False
            self.beat_strength *= math.exp(-5.5 * dt)
            waveform = np.zeros(256, dtype=np.float32)
        else:
            levels = self._demo_levels(self.time)
            rms = 0.15 + 0.05 * math.sin(self.time * 1.7)
            beat = False
            self.beat_strength *= math.exp(-3.0 * dt)
            waveform = np.sin(np.linspace(0, math.tau * 3, 256) + self.time * 2).astype(np.float32) * 0.4

        cfg = self.config
        up = exp_alpha(32.0 - 10.0 * cfg.smoothing, dt)
        down = exp_alpha(3.0 + 7.0 * cfg.smoothing, dt)
        rising = levels > self.smooth_bars
        alpha = np.where(rising, up, down).astype(np.float32)
        self.smooth_bars += (levels - self.smooth_bars) * alpha
        np.clip(self.smooth_bars, 0.0, 1.0, out=self.smooth_bars)

        new_peaks = self.smooth_bars > self.peak_bars
        self.peak_bars[new_peaks] = self.smooth_bars[new_peaks]
        self.peak_timer[new_peaks] = cfg.peak_hold
        falling = ~new_peaks
        self.peak_timer[falling] -= dt
        drop = falling & (self.peak_timer <= 0.0)
        self.peak_bars[drop] = np.maximum(
            self.smooth_bars[drop],
            np.maximum(0.0, self.peak_bars[drop] - cfg.peak_fall * dt),
        )

        n = self.config.bar_count
        bass = float(np.mean(self.smooth_bars[:max(1, n // 8)]))
        mid = float(np.mean(self.smooth_bars[n // 8:n // 2]))
        treble = float(np.mean(self.smooth_bars[n // 2:]))
        target_energy = float(np.mean(self.smooth_bars))
        self.energy += (target_energy - self.energy) * exp_alpha(4.0, dt)

        frame = self.frame
        frame.time = float(position)
        frame.dt = dt
        frame.playing = bool(playing and has_audio)
        frame.has_audio = bool(has_audio)
        frame.bars = self.smooth_bars
        frame.raw_bars = levels
        frame.peaks = self.peak_bars
        frame.waveform = waveform
        frame.rms = rms
        frame.bass = bass
        frame.mid = mid
        frame.treble = treble
        frame.energy = self.energy
        frame.beat = beat
        frame.beat_strength = float(self.beat_strength)
        frame.beat_phase = self.beat_phase
        return frame

    @staticmethod
    def _waveform(chunk: np.ndarray, count: int = 256) -> np.ndarray:
        if len(chunk) < count:
            return np.zeros(count, dtype=np.float32)
        trimmed = chunk[:len(chunk) // count * count]
        return trimmed.reshape(count, -1).mean(axis=1).astype(np.float32)
