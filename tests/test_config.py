"""Window sizing and settings-migration logic. No pygame or display access."""

from __future__ import annotations

import json

from avee.config import (
    AppConfig,
    default_window_size,
    initialize_window_size,
    load_settings,
    save_settings,
)


def test_default_window_size_is_quarter_of_desktop_area():
    assert default_window_size(1920, 1080) == (960, 540)


def test_default_window_size_respects_ui_minimums():
    assert default_window_size(800, 600) == (640, 420)


def test_default_window_size_floors_odd_dimensions():
    assert default_window_size(1367, 769) == (683, 420)


def test_default_window_size_is_never_zero():
    assert default_window_size(0, 0) == (640, 420)


def test_old_settings_migrate_to_adaptive_window(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"width": 1280, "height": 760, "volume": 0.5}), encoding="utf-8")

    config = load_settings(path)

    assert config.window_initialized is False
    assert (config.width, config.height) == (1280, 760)
    assert config.volume == 0.5

    assert initialize_window_size(config, 1920, 1080) is True
    assert (config.width, config.height) == (960, 540)
    assert config.window_initialized is True


def test_manual_size_survives_later_launches(tmp_path):
    path = tmp_path / "settings.json"
    config = AppConfig(width=900, height=500, window_initialized=True)
    save_settings(config, path)

    loaded = load_settings(path)
    assert loaded.window_initialized is True
    assert initialize_window_size(loaded, 1920, 1080) is False
    assert (loaded.width, loaded.height) == (900, 500)


def test_unknown_display_size_keeps_saved_size():
    config = AppConfig()

    assert initialize_window_size(config, 0, 0) is False
    assert config.window_initialized is False
    assert (config.width, config.height) == (1280, 760)
