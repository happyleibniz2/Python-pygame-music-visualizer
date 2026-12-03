"""Tempo and musical-phase tracking. Pure timing logic, no audio device."""

from __future__ import annotations

import statistics


class TempoTracker:
    """Estimate BPM from onset intervals and keep a stable four-beat phase."""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.bpm = 0.0
        self.phase = 0.0
        self.beat_index = 0
        self.last_beat_time: float | None = None
        self.intervals: list[float] = []
        self.downbeat = False

    @staticmethod
    def _fold_bpm(value: float) -> float:
        while value < 70.0:
            value *= 2.0
        while value > 180.0:
            value *= 0.5
        return value

    def update(self, dt: float, beat: bool, now: float) -> None:
        dt = min(0.25, max(0.0, float(dt)))
        self.downbeat = False
        if beat:
            if self.last_beat_time is not None:
                interval = float(now) - self.last_beat_time
                if 0.24 <= interval <= 2.0:
                    self.intervals.append(interval)
                    self.intervals = self.intervals[-12:]
                if len(self.intervals) >= 2:
                    self.bpm = self._fold_bpm(60.0 / statistics.median(self.intervals))
            self.last_beat_time = float(now)
            self.beat_index += 1
            self.phase = 0.0
            self.downbeat = (self.beat_index - 1) % 4 == 0
        else:
            rate = self.bpm / 60.0 if self.bpm > 0.0 else 2.0
            self.phase = (self.phase + dt * rate) % 1.0

    @property
    def bar_phase(self) -> float:
        if self.beat_index <= 0:
            return self.phase * 0.25
        return (((self.beat_index - 1) % 4) + self.phase) * 0.25
