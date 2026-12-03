"""Preset loading, defaults, and validation. Pure JSON/dict logic."""

from __future__ import annotations

import copy
import json
from pathlib import Path

from avee.config import PRESET_DIR

ELEMENT_TYPES = {"cover", "bars", "text", "particles"}
EFFECT_TYPES = {"color", "blur", "motion_blur", "rgb_split", "bloom", "mirror"}
PATH_SHAPES = {"circle", "line", "polygon", "letter", "vortex"}
SEGMENT_RENDERERS = {"bars", "round", "sharp", "line"}

DEFAULT_AUDIO = {
    "bar_count": 144,
    "fft_size": 2048,
    "smoothing": 0.82,
    "low_hz": 35.0,
    "high_hz": 17500.0,
    "beat_sensitivity": 1.5,
}

DEFAULT_BACKGROUND = {
    "mode": "cover_blur",
    "color_a": "#05070F",
    "color_b": "#0A1A2F",
    "color_c": "#142A44",
    "dim": 0.55,
    "vignette": 0.5,
    "cover_alpha": 0.45,
}

DEFAULT_EFFECTS = {
    "color": {"enabled": True, "saturation": 1.08, "contrast": 1.04, "brightness": 1.0, "gamma": 1.0, "tint": "#FFFFFF", "vignette": 0.0},
    "blur": {"enabled": False, "amount": 3.0, "mix": 0.25},
    "motion_blur": {"enabled": False, "decay": 0.82, "zoom": 0.0015, "shake_influence": 0.3},
    "rgb_split": {"enabled": False, "amount": 0.0025, "reactive": 1.0, "angle": 0.0},
    "bloom": {"enabled": True, "threshold": 0.55, "intensity": 0.5, "radius": 1.0},
    "mirror": {"enabled": False, "axis": "x", "mix": 0.5},
}


class PresetError(ValueError):
    pass


def _merge(defaults: dict, values: dict | None) -> dict:
    result = copy.deepcopy(defaults)
    if isinstance(values, dict):
        for key, value in values.items():
            if isinstance(value, dict) and isinstance(result.get(key), dict):
                result[key] = _merge(result[key], value)
            else:
                result[key] = copy.deepcopy(value)
    return result


def normalize_preset(data: dict) -> dict:
    if not isinstance(data, dict):
        raise PresetError("Preset root must be a JSON object")
    preset = {
        "name": str(data.get("name") or "Untitled"),
        "audio": _merge(DEFAULT_AUDIO, data.get("audio")),
        "background": _merge(DEFAULT_BACKGROUND, data.get("background")),
        "elements": copy.deepcopy(data.get("elements") or []),
        "effects": [],
    }
    if not isinstance(preset["elements"], list):
        raise PresetError("elements must be a list")
    for element in preset["elements"]:
        if not isinstance(element, dict):
            raise PresetError("Each element must be an object")
        kind = element.get("type")
        if kind not in ELEMENT_TYPES:
            raise PresetError(f"Unknown element type: {kind!r}")
        element.setdefault("visible", True)
        if kind == "bars":
            path = element.setdefault("path", {})
            if path.get("shape", "circle") not in PATH_SHAPES:
                raise PresetError(f"Unknown path shape: {path.get('shape')!r}")
            segments = element.setdefault("segments", [])
            if not isinstance(segments, list) or not segments:
                raise PresetError("Bars element needs at least one segment")
            for segment in segments:
                renderer = segment.get("renderer", "bars")
                if renderer not in SEGMENT_RENDERERS:
                    raise PresetError(f"Unknown segment renderer: {renderer!r}")

    raw_effects = data.get("effects") or []
    if not isinstance(raw_effects, list):
        raise PresetError("effects must be a list")
    seen = set()
    for effect in raw_effects:
        if not isinstance(effect, dict):
            raise PresetError("Each effect must be an object")
        kind = effect.get("type")
        if kind not in EFFECT_TYPES:
            raise PresetError(f"Unknown effect type: {kind!r}")
        if kind in seen:
            continue
        seen.add(kind)
        merged = _merge(DEFAULT_EFFECTS[kind], effect)
        merged["type"] = kind
        preset["effects"].append(merged)
    # Effects omitted from a preset still exist, disabled, so the UI can toggle them.
    for kind, defaults in DEFAULT_EFFECTS.items():
        if kind not in seen:
            effect = copy.deepcopy(defaults)
            effect["type"] = kind
            effect["enabled"] = False
            preset["effects"].append(effect)
    return preset


def load_preset(path: str | Path) -> dict:
    path = Path(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PresetError(f"Could not load preset {path}: {exc}") from exc
    preset = normalize_preset(data)
    preset["path"] = str(path)
    return preset


def available_presets(directory: Path | None = None) -> list[Path]:
    directory = directory or PRESET_DIR
    if not directory.is_dir():
        return []
    return sorted(directory.glob("*.json"), key=lambda p: p.name.casefold())


def resolve_preset(name_or_path: str | Path, directory: Path | None = None) -> Path:
    directory = directory or PRESET_DIR
    candidate = Path(name_or_path)
    if candidate.is_file():
        return candidate
    name = str(name_or_path)
    for path in (directory / name, directory / f"{name}.json"):
        if path.is_file():
            return path
    presets = available_presets(directory)
    for path in presets:
        if path.stem.casefold() == name.casefold():
            return path
    if presets:
        return presets[0]
    raise PresetError(f"No presets found in {directory}")
