"""Native file dialogs.

These functions are only called in response to an explicit user action in the
running application. Agents/headless tests must never call them.
"""

from __future__ import annotations

from pathlib import Path

AUDIO_FILETYPES = [
    ("Audio files", "*.mp3 *.flac *.ogg *.wav"),
    ("MP3", "*.mp3"),
    ("FLAC", "*.flac"),
    ("OGG Vorbis", "*.ogg"),
    ("WAV", "*.wav"),
    ("All files", "*.*"),
]


def choose_audio_files(initial_dir: str | Path | None = None) -> list[str]:
    import tkinter as tk
    from tkinter import filedialog

    root = tk.Tk()
    root.withdraw()
    try:
        root.attributes("-topmost", True)
        result = filedialog.askopenfilenames(
            parent=root,
            title="Open audio",
            initialdir=str(initial_dir) if initial_dir else None,
            filetypes=AUDIO_FILETYPES,
        )
        return list(result or ())
    finally:
        root.destroy()


def choose_folder(initial_dir: str | Path | None = None) -> str:
    import tkinter as tk
    from tkinter import filedialog

    root = tk.Tk()
    root.withdraw()
    try:
        root.attributes("-topmost", True)
        return filedialog.askdirectory(
            parent=root,
            title="Add music folder",
            initialdir=str(initial_dir) if initial_dir else None,
        ) or ""
    finally:
        root.destroy()
