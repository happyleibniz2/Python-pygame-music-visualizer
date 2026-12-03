from __future__ import annotations

import json

import pytest

from avee.scene.preset import DEFAULT_EFFECTS, PresetError, available_presets, load_preset, normalize_preset, resolve_preset


def test_all_five_built_in_presets_load():
    paths = available_presets()
    assert len(paths) == 5
    for path in paths:
        preset = load_preset(path)
        assert preset["name"]
        assert preset["elements"]
        assert set(preset) >= {"audio", "background", "elements", "effects"}
        assert {effect["type"] for effect in preset["effects"]} == set(DEFAULT_EFFECTS)
    assert resolve_preset("01_neon_orbit").name == "01_neon_orbit.json"
    assert resolve_preset("01_neon_orbit.json").name == "01_neon_orbit.json"


def test_defaults_and_disabled_missing_effects():
    preset = normalize_preset(
        {
            "name": "Test",
            "elements": [
                {"type": "bars", "path": {"shape": "circle"}, "segments": [{"renderer": "bars"}]}
            ],
            "effects": [{"type": "bloom", "intensity": 0.7}],
        }
    )
    assert preset["audio"]["bar_count"] == 144
    bloom = next(effect for effect in preset["effects"] if effect["type"] == "bloom")
    assert bloom["intensity"] == 0.7
    assert bloom["enabled"]
    assert all(not effect["enabled"] for effect in preset["effects"] if effect["type"] != "bloom")


def test_duplicate_effects_are_ignored():
    preset = normalize_preset(
        {
            "elements": [],
            "effects": [{"type": "blur", "amount": 2}, {"type": "blur", "amount": 8}],
        }
    )
    assert len(preset["effects"]) == 6
    assert sum(effect["type"] == "blur" for effect in preset["effects"]) == 1
    assert next(effect for effect in preset["effects"] if effect["type"] == "blur")["amount"] == 2


@pytest.mark.parametrize(
    "data",
    [
        [],
        {"elements": [{"type": "unknown"}]},
        {"elements": [{"type": "bars", "path": {"shape": "spiral"}, "segments": [{"renderer": "bars"}]}]},
        {"elements": [{"type": "bars", "segments": [{"renderer": "glow"}]}]},
        {"elements": [{"type": "bars", "segments": []}]},
        {"elements": [], "effects": [{"type": "unknown"}]},
    ],
)
def test_invalid_presets_raise_clear_errors(data):
    with pytest.raises(PresetError):
        normalize_preset(data)


def test_json_error_is_wrapped(tmp_path):
    path = tmp_path / "broken.json"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(PresetError):
        load_preset(path)


def test_shipped_presets_are_json_objects():
    for path in available_presets():
        data = json.loads(path.read_text(encoding="utf-8"))
        assert isinstance(data, dict)
