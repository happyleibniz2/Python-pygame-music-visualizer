"""Small dependency-light self-test. Never initializes pygame, GL, or audio."""

from __future__ import annotations

import numpy as np

from avee.audio.analyzer import AnalyzerConfig, SpectrumAnalyzer
from avee.audio.clock import PlaybackClock
from avee.audio.library import Playlist
from avee.gfx.paths import sample_path
from avee.scene.preset import available_presets, load_preset
from avee.util.colors import hex_to_rgba, rgba_to_hex


def run_selftest() -> int:
    checks: list[tuple[str, bool]] = []

    clock = PlaybackClock(duration=100)
    clock.start(10, now=0)
    clock.pause(now=2.5)
    clock.seek(40, running=True, now=3)
    checks.append(("playback clock", abs(clock.position(now=4.25) - 41.25) < 1e-8))

    pcm = np.zeros(22050, dtype=np.float32)
    pcm[2205::2205] = 0.95
    analyzer = SpectrumAnalyzer(AnalyzerConfig(sample_rate=22050, fft_size=1024, bar_count=48))
    analyzer.set_track(pcm, 22050)
    frame = analyzer.update(0.1, 1 / 60, True)
    checks.append(("numpy analyzer", len(frame.bars) == 48 and np.all(np.isfinite(frame.bars)) and frame.rms > 0))

    paths_ok = True
    for shape in ("circle", "line", "polygon", "vortex"):
        path = sample_path({"shape": shape}, 64, 800, 600)
        paths_ok &= path.positions.shape == (64, 2)
        paths_ok &= bool(np.all(np.isfinite(path.positions)) and np.all(np.isfinite(path.normals)))
    checks.append(("path samplers", paths_ok))

    preset_paths = available_presets()
    presets_ok = len(preset_paths) >= 5
    for path in preset_paths:
        preset = load_preset(path)
        presets_ok &= bool(preset["elements"]) and len(preset["effects"]) == 6
    checks.append(("built-in presets", presets_ok))

    playlist = Playlist()
    playlist.set_files(["a.mp3", "b.ogg", "notes.txt"])
    checks.append(("playlist", len(playlist) == 2 and playlist.next() == "b.ogg"))
    checks.append(("colors", rgba_to_hex(hex_to_rgba("#12ABEF")) == "#12ABEF"))

    failed = 0
    for name, passed in checks:
        print(f"{'PASS' if passed else 'FAIL'}: {name}")
        failed += not passed
    print(f"{len(checks) - failed}/{len(checks)} checks passed; no window or audio device used")
    return 1 if failed else 0
