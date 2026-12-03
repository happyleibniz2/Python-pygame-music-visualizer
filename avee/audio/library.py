"""Playlist and folder scanning. No pygame dependencies."""

from __future__ import annotations

import random
from pathlib import Path

AUDIO_EXTENSIONS = {".mp3", ".flac", ".ogg", ".wav"}


def is_audio_file(path: str | Path) -> bool:
    return Path(path).suffix.lower() in AUDIO_EXTENSIONS


def scan_folder(folder: str | Path, recursive: bool = False) -> list[str]:
    folder = Path(folder)
    if not folder.is_dir():
        return []
    iterator = folder.rglob("*") if recursive else folder.iterdir()
    files = [p for p in iterator if p.is_file() and is_audio_file(p)]
    return [str(p) for p in sorted(files, key=lambda p: p.name.casefold())]


class Playlist:
    def __init__(self) -> None:
        self.tracks: list[str] = []
        self.index = -1
        self.shuffle = False
        self.repeat = "all"  # off, all, one
        self._history: list[int] = []

    def __len__(self) -> int:
        return len(self.tracks)

    @property
    def current(self) -> str | None:
        if 0 <= self.index < len(self.tracks):
            return self.tracks[self.index]
        return None

    def set_files(self, files: list[str], start_index: int = 0) -> str | None:
        self.tracks = [str(Path(f)) for f in files if is_audio_file(f)]
        self._history.clear()
        if not self.tracks:
            self.index = -1
            return None
        self.index = max(0, min(len(self.tracks) - 1, start_index))
        return self.current

    def add_files(self, files: list[str]) -> None:
        for file in files:
            if is_audio_file(file):
                self.tracks.append(str(Path(file)))
        if self.index < 0 and self.tracks:
            self.index = 0

    def add_folder(self, folder: str | Path, recursive: bool = False) -> int:
        files = scan_folder(folder, recursive)
        self.add_files(files)
        return len(files)

    def play_index(self, index: int) -> str | None:
        if 0 <= index < len(self.tracks):
            if self.index >= 0:
                self._history.append(self.index)
            self.index = index
            return self.current
        return None

    def _random_index(self) -> int:
        if len(self.tracks) <= 1:
            return self.index
        choices = [i for i in range(len(self.tracks)) if i != self.index]
        return random.choice(choices)

    def next(self, automatic: bool = False) -> str | None:
        if not self.tracks:
            return None
        if automatic and self.repeat == "one":
            return self.current
        if self.shuffle:
            return self.play_index(self._random_index())
        if self.index + 1 < len(self.tracks):
            return self.play_index(self.index + 1)
        if self.repeat == "all" or not automatic:
            return self.play_index(0)
        return None

    def previous(self) -> str | None:
        if not self.tracks:
            return None
        if self.shuffle and self._history:
            self.index = self._history.pop()
            return self.current
        if self.index > 0:
            return self.play_index(self.index - 1)
        return self.play_index(len(self.tracks) - 1)
