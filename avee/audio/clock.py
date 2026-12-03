"""Seek-aware playback clock.

Pure logic, independently testable without pygame or an audio device.
"""

from __future__ import annotations

import time


class PlaybackClock:
    def __init__(self, duration: float = 0.0, visual_offset: float = 0.0) -> None:
        self.duration = max(0.0, float(duration))
        self.visual_offset = float(visual_offset)
        self._base = 0.0
        self._anchor = time.monotonic()
        self._running = False

    @staticmethod
    def _now(now: float | None) -> float:
        return time.monotonic() if now is None else float(now)

    @property
    def running(self) -> bool:
        return self._running

    @property
    def base_position(self) -> float:
        return self._base

    def set_duration(self, duration: float) -> None:
        self.duration = max(0.0, float(duration))

    def _clamp(self, position: float) -> float:
        position = max(0.0, position)
        if self.duration > 0.0:
            position = min(position, self.duration)
        return position

    def start(self, position: float = 0.0, now: float | None = None) -> None:
        self._base = self._clamp(position)
        self._anchor = self._now(now)
        self._running = True

    def stop(self, now: float | None = None) -> None:
        self._base = self.position(now)
        self._running = False

    def reset(self) -> None:
        self._base = 0.0
        self._anchor = time.monotonic()
        self._running = False

    def pause(self, now: float | None = None) -> None:
        if self._running:
            self._base = self.position(now)
            self._running = False

    def resume(self, now: float | None = None) -> None:
        if not self._running:
            self._anchor = self._now(now)
            self._running = True

    def seek(self, position: float, running: bool | None = None, now: float | None = None) -> None:
        self._base = self._clamp(position)
        self._anchor = self._now(now)
        if running is not None:
            self._running = bool(running)

    def position(self, now: float | None = None, apply_visual_offset: bool = False) -> float:
        position = self._base
        if self._running:
            position += max(0.0, self._now(now) - self._anchor)
        if apply_visual_offset:
            position += self.visual_offset
        return self._clamp(position)

    def sync(self, stream_position: float, now: float | None = None, tolerance: float = 0.15) -> bool:
        """Correct drift against the backend's absolute stream position.

        Small differences are ignored to keep the visual clock smooth. Returns
        True when a correction was applied.
        """
        if not self._running:
            return False
        current = self.position(now)
        if abs(stream_position - current) <= tolerance:
            return False
        self._base = self._clamp(stream_position)
        self._anchor = self._now(now)
        return True

    def fraction(self, now: float | None = None) -> float:
        if self.duration <= 0.0:
            return 0.0
        return self.position(now) / self.duration
