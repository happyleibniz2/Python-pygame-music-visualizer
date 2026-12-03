"""Test-wide classroom/headless safeguards. No display or mixer API is used."""

from __future__ import annotations

import os

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"

import numpy as np
import pytest


@pytest.fixture
def sine_pcm():
    def make(frequency: float = 440.0, seconds: float = 2.0, sample_rate: int = 16000):
        time = np.arange(int(seconds * sample_rate), dtype=np.float32) / sample_rate
        return (0.8 * np.sin(2.0 * np.pi * frequency * time)).astype(np.float32)

    return make
