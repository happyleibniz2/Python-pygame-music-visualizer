"""Audio-engine state tests with fake Sound/Channel objects, never a mixer."""

from __future__ import annotations

import numpy as np
import pytest

from avee.audio.engine import AudioEngine, TrackData
from avee.audio.metadata import TrackInfo


class FakeChannel:
    def __init__(self, busy: bool = True) -> None:
        self.volume = 1.0
        self.busy = busy
        self.stopped = False

    def set_volume(self, value: float) -> None:
        self.volume = value

    def stop(self) -> None:
        self.stopped = True
        self.busy = False

    def get_pos(self) -> int:
        return 0

    def get_busy(self) -> bool:
        return self.busy


class FakeSound:
    def __init__(self, channel: FakeChannel | None) -> None:
        self.channel = channel

    def play(self):
        return self.channel


def fake_track() -> TrackData:
    pcm = np.zeros((4410, 2), dtype=np.int16)
    return TrackData(
        path="fake.wav",
        info=TrackInfo(path="fake.wav", title="Fake", artist="Test", duration=0.1),
        pcm=pcm,
        mono=np.zeros(4410, dtype=np.float32),
        sample_rate=44100,
    )


def test_failed_channel_start_is_paused_and_retryable():
    engine = AudioEngine()
    track = fake_track()
    engine._make_sound = lambda position: FakeSound(None)
    with pytest.raises(RuntimeError, match="No free mixer channel"):
        engine.play_track(track)
    assert engine.track is track
    assert engine.paused
    assert not engine.is_playing
    assert not engine.clock.running

    channel = FakeChannel()
    engine._make_sound = lambda position: FakeSound(channel)
    engine.resume()
    assert engine.is_playing
    assert engine.clock.running
    assert channel.volume == engine.volume


def test_volume_is_applied_once_to_channel():
    engine = AudioEngine(volume=0.8)
    channel = FakeChannel()
    engine._make_sound = lambda position: FakeSound(channel)
    engine.play_track(fake_track())
    engine.set_volume(0.5)
    assert channel.volume == 0.5


def test_end_event_pauses_and_can_be_consumed_once():
    engine = AudioEngine()
    channel = FakeChannel(busy=False)
    engine._make_sound = lambda position: FakeSound(channel)
    engine.play_track(fake_track())
    engine.update()
    assert engine.paused
    assert not engine.is_playing
    assert engine.consume_ended()
    assert not engine.consume_ended()
