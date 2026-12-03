from __future__ import annotations

import pytest

from avee.audio.clock import PlaybackClock


def test_play_pause_resume_and_seek_use_monotonic_math():
    clock = PlaybackClock(duration=100)
    clock.start(20, now=100)
    assert clock.position(now=101) == 21
    clock.pause(now=102)
    assert clock.position(now=110) == 22
    assert not clock.running
    clock.resume(now=110)
    assert clock.position(now=111) == 23
    clock.seek(50, running=False, now=112)
    assert clock.position(now=120) == 50
    clock.resume(now=120)
    assert clock.position(now=121.5) == 51.5


def test_duration_clamping_and_visual_offset():
    clock = PlaybackClock(duration=100, visual_offset=0.25)
    clock.start(99.5, now=0)
    assert clock.position(now=2) == 100
    clock.seek(-10, running=False, now=3)
    assert clock.position(now=4) == 0
    clock.seek(10, running=True, now=4)
    assert clock.position(now=4.5) == 10.5
    assert clock.position(now=4.5, apply_visual_offset=True) == 10.75
    assert clock.fraction(now=4.5) == pytest.approx(0.105)


def test_stream_sync_ignores_small_drift_and_corrects_large_drift():
    clock = PlaybackClock(duration=100)
    clock.start(10, now=0)
    assert not clock.sync(11.05, now=1, tolerance=0.15)
    assert clock.sync(15, now=1, tolerance=0.15)
    assert clock.position(now=1) == 15
    assert clock.position(now=2) == 16
    clock.pause(now=2)
    assert not clock.sync(80, now=3)


def test_stop_and_reset():
    clock = PlaybackClock(duration=0)
    clock.start(5, now=0)
    clock.stop(now=2)
    assert clock.base_position == 7
    assert not clock.running
    clock.reset()
    assert clock.position() == 0
