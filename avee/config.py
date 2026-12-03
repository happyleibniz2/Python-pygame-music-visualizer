"""Application configuration and settings persistence.

Import-safe: no pygame, OpenGL, window, or audio initialization.
"""

from __future__ import annotations

import json
import os
import sys
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path
from typing import Any

from avee.util.logging import get_logger

log = get_logger("config")

PACKAGE_DIR = Path(__file__).resolve().parent
ROOT_DIR = PACKAGE_DIR.parent
ASSETS_DIR = ROOT_DIR / "assets"
FONT_DIR = ASSETS_DIR / "fonts"
PRESET_DIR = ASSETS_DIR / "presets"
SHADER_DIR = PACKAGE_DIR / "gfx" / "shaders"

FONT_FILES = {
    "display": FONT_DIR / "orbitron-medium.otf",
    "body": FONT_DIR / "orkney-light.otf",
    "mono": FONT_DIR / "notomono-regular.ttf",
    "script": FONT_DIR / "greatvibes-regular.otf",
}


def default_window_size(screen_width: int, screen_height: int) -> tuple[int, int]:
    """Half of each desktop dimension, i.e. one quarter of desktop area.

    The existing practical UI minimums keep the result usable on small displays.
    """
    return (
        max(640, max(1, int(screen_width)) // 2),
        max(420, max(1, int(screen_height)) // 2),
    )


def settings_path() -> Path:
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
        return base / "AveePy" / "settings.json"
    base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return base / "aveepy" / "settings.json"


@dataclass
class AppConfig:
    width: int = 1280
    height: int = 760
    window_initialized: bool = False  # desktop-relative first-launch size applied
    vsync: bool = True
    fps_cap: int = 120
    render_scale: float = 1.0
    fullscreen: bool = False
    autohide_ui: bool = True
    show_fps: bool = True
    volume: float = 0.8
    last_folder: str = ""
    preset: str = "01_neon_orbit"
    mixer_rate: int = 44100
    fft_size: int = 2048
    bar_count: int = 144
    low_hz: float = 35.0
    high_hz: float = 17500.0
    smoothing: float = 0.82
    beat_sensitivity: float = 1.5
    vis_offset_ms: float = 0.0
    shake: float = 1.0
    pulse: float = 1.0
    recent_files: list[str] = field(default_factory=list)

    def sanitize(self) -> "AppConfig":
        self.width = max(640, int(self.width))
        self.height = max(420, int(self.height))
        self.render_scale = min(1.5, max(0.4, float(self.render_scale)))
        self.volume = min(1.0, max(0.0, float(self.volume)))
        self.shake = min(2.0, max(0.0, float(self.shake)))
        self.pulse = min(2.0, max(0.0, float(self.pulse)))
        self.fps_cap = max(0, int(self.fps_cap))
        self.bar_count = max(16, min(512, int(self.bar_count)))
        self.fft_size = max(256, min(8192, int(self.fft_size)))
        self.recent_files = [str(p) for p in self.recent_files[:12] if p]
        return self

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AppConfig":
        allowed = {f.name for f in fields(cls)}
        kwargs = {key: value for key, value in data.items() if key in allowed}
        try:
            return cls(**kwargs).sanitize()
        except (TypeError, ValueError):
            log.warning("Invalid settings values; using defaults")
            return cls()

    def remember_file(self, path: str) -> None:
        path = str(path)
        self.recent_files = [p for p in self.recent_files if p != path]
        self.recent_files.insert(0, path)
        self.recent_files = self.recent_files[:12]
        folder = str(Path(path).parent)
        self.last_folder = folder


def initialize_window_size(config: AppConfig, screen_width: int, screen_height: int) -> bool:
    """Apply the desktop-relative size once, preserving later manual resizes.

    Returns True when the adaptive size was applied. Settings saved by older
    versions lack ``window_initialized`` and are migrated on their first launch.
    """
    if config.window_initialized or screen_width <= 0 or screen_height <= 0:
        return False
    config.width, config.height = default_window_size(screen_width, screen_height)
    config.window_initialized = True
    return True


def load_settings(path: Path | None = None) -> AppConfig:
    path = path or settings_path()
    try:
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return AppConfig.from_dict(data)
    except (OSError, json.JSONDecodeError) as exc:
        log.warning("Could not read settings %s: %s", path, exc)
    return AppConfig()


def save_settings(config: AppConfig, path: Path | None = None) -> None:
    path = path or settings_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(config.to_dict(), indent=2), encoding="utf-8")
    except OSError as exc:
        log.warning("Could not save settings %s: %s", path, exc)
