"""Shared per-frame animation state for the visualizer."""

from __future__ import annotations

import math

import numpy as np

from avee.audio.analyzer import AudioFrame
from avee.util.mathx import exp_alpha


class SceneState:
    def __init__(self) -> None:
        self.time = 0.0
        self.dt = 1.0 / 60.0
        self.frame = AudioFrame()
        self.viewport = (1280, 760)
        self.title = "Avee Py"
        self.artist = "OpenGL Visualizer"
        self.duration = 0.0
        self.position = 0.0
        self.playing = False
        self.palette: list[tuple[float, float, float, float]] = []
        self.shake = np.zeros(2, dtype=np.float32)
        self._shake_target = np.zeros(2, dtype=np.float32)
        self.rotation = 0.0
        self.zoom = 1.0
        self.shake_intensity = 1.0
        self.pulse_intensity = 1.0
        self.pulse = 0.0

    def set_track(self, title: str, artist: str, duration: float, palette: list) -> None:
        self.title = title
        self.artist = artist
        self.duration = duration
        self.position = 0.0
        self.palette = palette
        self.shake.fill(0.0)
        self._shake_target.fill(0.0)

    def update(self, frame: AudioFrame, dt: float, viewport: tuple[int, int], position: float) -> None:
        self.dt = dt
        self.time += dt
        self.frame = frame
        self.viewport = viewport
        self.position = position
        self.playing = frame.playing
        min_dim = max(1.0, min(viewport))
        self.pulse = frame.beat_strength * self.pulse_intensity
        if frame.beat:
            amplitude = min_dim * (0.004 + 0.012 * frame.beat_strength) * self.shake_intensity
            angle = np.random.uniform(0.0, math.tau)
            self._shake_target[:] = (math.cos(angle) * amplitude, math.sin(angle) * amplitude)
        else:
            self._shake_target *= math.exp(-10.0 * dt)
        blend = exp_alpha(18.0, dt)
        self.shake += (self._shake_target - self.shake) * blend
        self.rotation += dt * (0.04 + frame.beat_strength * 0.18)
        self.zoom = 1.0 + frame.beat_strength * 0.012
