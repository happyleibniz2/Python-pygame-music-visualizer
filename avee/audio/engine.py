"""Pygame mixer playback with reliable seeking via predecoded PCM.

No pygame import or audio initialization happens at module import time.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np

from avee.audio.clock import PlaybackClock
from avee.audio.metadata import TrackInfo, load_cover_surface, read_metadata
from avee.util.logging import get_logger

log = get_logger("engine")


@dataclass(slots=True)
class TrackData:
    path: str
    info: TrackInfo
    pcm: np.ndarray  # int16, interleaved stereo, shape (frames, 2)
    mono: np.ndarray  # float32 mono used by the analyzer
    sample_rate: int
    cover_surface: object | None = None

    @property
    def title(self) -> str:
        return self.info.title

    @property
    def artist(self) -> str:
        return self.info.artist

    @property
    def duration(self) -> float:
        return self.info.duration


class AudioEngine:
    def __init__(self, sample_rate: int = 44100, volume: float = 0.8, visual_offset_ms: float = 0.0) -> None:
        self.sample_rate = int(sample_rate)
        self.volume = float(volume)
        self.clock = PlaybackClock(visual_offset=visual_offset_ms / 1000.0)
        self.track: TrackData | None = None
        self._sound = None
        self._channel = None
        self._started = False
        self.paused = False
        self._stream_origin = 0.0
        self._ended = False
        self._initialized = False

    def initialize(self) -> None:
        """Open the mixer. Human-run app only; never called by headless tests."""
        import pygame

        if not pygame.mixer.get_init():
            pygame.mixer.init(frequency=self.sample_rate, size=-16, channels=2, buffer=512)
        else:
            pygame.mixer.quit()
            pygame.mixer.init(frequency=self.sample_rate, size=-16, channels=2, buffer=512)
        pygame.mixer.set_num_channels(8)
        actual = pygame.mixer.get_init()
        if actual is None:
            raise RuntimeError("Mixer initialization did not complete")
        frequency, sample_format, channels = actual
        if sample_format != -16 or channels != 2:
            raise RuntimeError("Avee Py requires a signed 16-bit stereo mixer")
        self.sample_rate = int(frequency)
        self._initialized = True

    @property
    def initialized(self) -> bool:
        return self._initialized

    @property
    def has_track(self) -> bool:
        return self.track is not None

    @property
    def is_playing(self) -> bool:
        return self.track is not None and self._started and not self.paused

    @property
    def duration(self) -> float:
        return self.track.duration if self.track else 0.0

    @property
    def position(self) -> float:
        return self.clock.position(apply_visual_offset=False)

    @property
    def visual_position(self) -> float:
        return self.clock.position(apply_visual_offset=True)

    def decode(self, path: str | Path) -> TrackData:
        """Decode a file into playback/analysis PCM. Safe to run in a worker thread."""
        path = str(path)
        pcm: np.ndarray | None = None
        try:
            pcm = self._decode_soundfile(path)
        except ImportError:
            pass
        except Exception as exc:
            log.debug("soundfile decode failed for %s: %s", path, exc)
        if pcm is None:
            pcm = self._decode_pygame(path)

        pcm = np.ascontiguousarray(pcm, dtype=np.int16)
        mono = pcm.astype(np.float32).mean(axis=1) / 32768.0
        duration = len(pcm) / float(self.sample_rate) if self.sample_rate else 0.0
        info = read_metadata(path, duration)
        info.duration = duration or info.duration
        cover = load_cover_surface(info.cover_bytes)
        return TrackData(path=path, info=info, pcm=pcm, mono=mono, sample_rate=self.sample_rate, cover_surface=cover)

    def _decode_soundfile(self, path: str) -> np.ndarray:
        import soundfile as sf

        data, rate = sf.read(path, dtype="float32", always_2d=True)
        if data.size == 0:
            raise ValueError("Empty audio file")
        if data.shape[1] == 1:
            data = np.repeat(data, 2, axis=1)
        elif data.shape[1] > 2:
            data = data[:, :2]
        if rate != self.sample_rate:
            data = self._resample_linear(data, rate, self.sample_rate)
        data = np.clip(data, -1.0, 1.0)
        return (data * 32767.0).astype("<i2")

    @staticmethod
    def _resample_linear(data: np.ndarray, source_rate: int, target_rate: int) -> np.ndarray:
        if source_rate <= 0 or target_rate <= 0 or len(data) < 2:
            return data
        target_len = max(2, int(round(len(data) * target_rate / source_rate)))
        old_x = np.arange(len(data), dtype=np.float64)
        new_x = np.linspace(0.0, len(data) - 1, target_len)
        channels = [np.interp(new_x, old_x, data[:, ch]) for ch in range(data.shape[1])]
        return np.stack(channels, axis=1).astype(np.float32)

    def _decode_pygame(self, path: str) -> np.ndarray:
        import pygame

        sound = pygame.mixer.Sound(path)
        try:
            array = pygame.sndarray.array(sound)
        finally:
            del sound
        if array.ndim == 1:
            array = np.repeat(array[:, None], 2, axis=1)
        elif array.shape[1] > 2:
            array = array[:, :2]
        return np.ascontiguousarray(array, dtype=np.int16)

    def _make_sound(self, position: float):
        import pygame

        if self.track is None:
            return None
        frames = len(self.track.pcm)
        if frames == 0:
            return None
        start = max(0, min(frames - 1, int(position * self.track.sample_rate)))
        buffer = self.track.pcm[start:].tobytes()
        return pygame.mixer.Sound(buffer=buffer)

    def play_track(self, track: TrackData, position: float = 0.0, autoplay: bool = True) -> None:
        self.stop()
        self.track = track
        self.clock = PlaybackClock(duration=track.duration, visual_offset=self.clock.visual_offset)
        self._ended = False
        self.paused = not autoplay
        self._stream_origin = position
        try:
            if autoplay:
                self._start_at(position)
            else:
                self.clock.seek(position, running=False)
        except Exception:
            self._channel = None
            self._sound = None
            self._started = False
            self.paused = True
            self.clock.seek(position, running=False)
            raise

    def _start_at(self, position: float) -> None:
        if self.track is None:
            raise RuntimeError("No track is loaded")
        sound = self._make_sound(position)
        if sound is None:
            raise RuntimeError("The decoded track is empty")
        channel = sound.play()
        if channel is None:
            raise RuntimeError("No free mixer channel is available")
        self._sound = sound
        self._channel = channel
        self._channel.set_volume(self.volume)
        self._stream_origin = position
        self._started = True
        self.paused = False
        self._ended = False
        self.clock.start(position)

    def pause(self) -> None:
        if not self.is_playing:
            return
        if self._channel is not None:
            self._channel.pause()
        self.clock.pause()
        self.paused = True

    def resume(self) -> None:
        if self.track is None or not self.paused:
            return
        if self._channel is not None and self._started:
            self._channel.unpause()
            self.clock.resume()
            self.paused = False
        else:
            position = self.clock.position()
            if self.duration > 0.0 and position >= self.duration:
                position = 0.0
            self._start_at(position)

    def toggle_pause(self) -> None:
        if self.track is None:
            return
        if self.paused or not self._started:
            self.resume()
        else:
            self.pause()

    def seek(self, seconds: float) -> None:
        if self.track is None:
            return
        seconds = max(0.0, min(self.duration, float(seconds)))
        was_playing = self.is_playing
        if self._channel is not None:
            self._channel.stop()
        self._channel = None
        self._sound = None
        self._started = False
        self._ended = False
        try:
            if was_playing:
                self._start_at(seconds)
            else:
                self.paused = True
                self.clock.seek(seconds, running=False)
        except Exception:
            self._channel = None
            self._sound = None
            self._started = False
            self.paused = True
            self.clock.seek(seconds, running=False)
            raise

    def seek_relative(self, delta: float) -> None:
        self.seek(self.position + delta)

    def set_volume(self, volume: float) -> None:
        self.volume = max(0.0, min(1.0, float(volume)))
        if self._channel is not None:
            self._channel.set_volume(self.volume)

    def update(self) -> None:
        if not self.is_playing or self._channel is None:
            return
        try:
            stream_ms = self._channel.get_pos()
        except Exception:
            stream_ms = -1
        if stream_ms >= 0:
            self.clock.sync(self._stream_origin + stream_ms / 1000.0)
        try:
            busy = bool(self._channel.get_busy())
        except Exception:
            busy = True
        if not busy and not self.paused:
            self.clock.seek(self.duration, running=False)
            self._ended = True
            self._started = False
            self.paused = True

    def consume_ended(self) -> bool:
        ended = self._ended
        self._ended = False
        return ended

    def stop(self) -> None:
        if self._channel is not None:
            try:
                self._channel.stop()
            except Exception:
                pass
        self._channel = None
        self._sound = None
        self._started = False
        self.paused = False
        self.clock.stop()
        self.clock.reset()

    def close(self) -> None:
        self.stop()
        if self._initialized:
            import pygame

            try:
                pygame.mixer.quit()
            except pygame.error:
                pass
            self._initialized = False
