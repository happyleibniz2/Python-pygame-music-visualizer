from __future__ import annotations

import numpy as np

from avee.audio.analyzer import AnalyzerConfig, SpectrumAnalyzer


def make_analyzer(sample_rate: int = 16000, bars: int = 48) -> SpectrumAnalyzer:
    return SpectrumAnalyzer(
        AnalyzerConfig(
            sample_rate=sample_rate,
            fft_size=512,
            bar_count=bars,
            low_hz=40,
            high_hz=min(7800, sample_rate // 2 - 100),
            smoothing=0.5,
        )
    )


def test_sine_peak_tracks_input_frequency(sine_pcm):
    analyzer = make_analyzer()
    analyzer.set_track(sine_pcm(440), 16000)
    for index in range(1, 50):
        frame = analyzer.update(index / 60, 1 / 60, True)
    centers = np.sqrt(analyzer.edges[:-1] * analyzer.edges[1:])
    expected = int(np.argmin(np.abs(centers - 440)))
    assert int(np.argmax(frame.raw_bars)) == expected
    assert frame.raw_bars[expected] > 0.5
    assert 0.45 < frame.rms < 0.65
    assert np.all(np.isfinite(frame.bars))
    assert np.all((frame.bars >= 0) & (frame.bars <= 1))


def test_spectrum_uses_legacy_peak_normalization(sine_pcm):
    analyzer = make_analyzer()
    analyzer.set_track(sine_pcm(440), 16000)
    for index in range(40):
        frame = analyzer.update(index / 60, 1 / 60, True)
    assert abs(float(np.max(frame.raw_bars)) - 1.0) < 1e-5
    # A steady tone must stay pinned at the normalized peak (no float32 plateau flap).
    assert float(np.max(frame.bars)) > 0.99


def test_silence_is_zero_and_pause_decays(sine_pcm):
    analyzer = make_analyzer()
    analyzer.set_track(np.zeros(16000, dtype=np.float32), 16000)
    frame = analyzer.update(0.2, 1 / 60, True)
    assert np.all(frame.raw_bars == 0)
    assert frame.rms == 0

    analyzer.set_track(sine_pcm(440), 16000)
    for index in range(25):
        analyzer.update(index / 60, 1 / 60, True)
    assert np.max(analyzer.smooth_bars) > 0.2
    for index in range(25, 90):
        frame = analyzer.update(index / 60, 1 / 60, False)
    assert not frame.playing
    assert np.max(frame.bars) < 0.05


def test_peak_hold_and_idle_demo_are_bounded(sine_pcm):
    analyzer = make_analyzer()
    analyzer.set_track(sine_pcm(440), 16000)
    for index in range(40):
        frame = analyzer.update(index / 60, 1 / 60, True)
        assert np.all(frame.peaks + 1e-6 >= frame.bars)
        assert np.all(frame.peaks <= 1)

    idle = make_analyzer()
    idle.set_track(None)
    frame = idle.update(0, 1 / 60, False)
    assert not frame.has_audio
    assert np.any(frame.bars >= 0)
    assert np.all(np.isfinite(frame.waveform))


def test_beat_impulses_and_refractory():
    rate = 8000
    pcm = np.zeros(rate * 2, dtype=np.float32)
    burst_t = np.arange(60, dtype=np.float32) / rate
    burst = (np.sin(2 * np.pi * 180 * burst_t) * np.exp(-burst_t * 35)).astype(np.float32)
    for onset in np.arange(0.15, 2.0, 0.25):
        start = int(onset * rate)
        pcm[start:start + len(burst)] += burst
    analyzer = SpectrumAnalyzer(
        AnalyzerConfig(sample_rate=rate, fft_size=256, bar_count=24, low_hz=40, high_hz=3800, beat_sensitivity=1.0)
    )
    analyzer.set_track(pcm, rate)
    beats = 0
    for position in np.arange(0.0, 2.0, 1 / 60):
        frame = analyzer.update(float(position), 1 / 60, True)
        beats += int(frame.beat)
        assert 0 <= frame.beat_strength <= 1
    assert beats > 0
    assert beats <= 16
