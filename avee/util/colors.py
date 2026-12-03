"""Color parsing and blending helpers. No pygame/OpenGL dependencies."""

from __future__ import annotations

import colorsys
from typing import Iterable, Sequence

RGBA = tuple[float, float, float, float]


def clamp01(value: float) -> float:
    return 0.0 if value < 0.0 else 1.0 if value > 1.0 else value


def rgba(r: float, g: float, b: float, a: float = 1.0) -> RGBA:
    return (clamp01(r), clamp01(g), clamp01(b), clamp01(a))


def hex_to_rgba(value: str | Sequence[int] | Sequence[float] | None, alpha: float | None = None) -> RGBA:
    """Parse #RGB, #RRGGBB, #RRGGBBAA, or numeric sequences into floats 0..1."""
    if value is None:
        result = (1.0, 1.0, 1.0, 1.0)
    elif isinstance(value, str):
        text = value.strip().lstrip("#")
        if len(text) == 3:
            text = "".join(ch * 2 for ch in text)
        if len(text) == 6:
            text += "FF"
        if len(text) != 8:
            raise ValueError(f"Invalid color: {value!r}")
        try:
            parts = [int(text[i:i + 2], 16) / 255.0 for i in range(0, 8, 2)]
        except ValueError as exc:
            raise ValueError(f"Invalid color: {value!r}") from exc
        result = (parts[0], parts[1], parts[2], parts[3])
    else:
        parts = list(value)
        if len(parts) == 3:
            parts.append(255 if any(p > 1 for p in parts) else 1.0)
        if len(parts) != 4:
            raise ValueError(f"Invalid color sequence: {value!r}")
        scale = 255.0 if any(p > 1.0 for p in parts[:3]) else 1.0
        result = tuple(clamp01(float(p) / scale) for p in parts)  # type: ignore[assignment]
    if alpha is not None:
        result = (result[0], result[1], result[2], clamp01(alpha))
    return result


def rgba_to_hex(color: Sequence[float], include_alpha: bool = False) -> str:
    values = [max(0, min(255, int(round(c * 255)))) for c in color]
    if include_alpha and len(values) > 3:
        return "#" + "".join(f"{v:02X}" for v in values[:4])
    return "#" + "".join(f"{v:02X}" for v in values[:3])


def with_alpha(color: Sequence[float], alpha: float) -> RGBA:
    return (color[0], color[1], color[2], clamp01(alpha))


def lerp_color(a: Sequence[float], b: Sequence[float], t: float) -> RGBA:
    t = clamp01(t)
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(4))  # type: ignore[return-value]


def hsv_to_rgb(h: float, s: float, v: float, a: float = 1.0) -> RGBA:
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, clamp01(s), clamp01(v))
    return (r, g, b, clamp01(a))


def rgb_to_hsv(color: Sequence[float]) -> tuple[float, float, float]:
    return colorsys.rgb_to_hsv(color[0], color[1], color[2])


def saturate(color: Sequence[float], amount: float) -> RGBA:
    h, s, v = rgb_to_hsv(color)
    return hsv_to_rgb(h, s * amount, v, color[3] if len(color) > 3 else 1.0)


def luminance(color: Sequence[float]) -> float:
    return 0.2126 * color[0] + 0.7152 * color[1] + 0.0722 * color[2]


def vibrance(color: Sequence[float]) -> float:
    h, s, v = rgb_to_hsv(color)
    return s * (0.35 + 0.65 * v)


def average_colors(colors: Iterable[Sequence[float]]) -> RGBA:
    items = list(colors)
    if not items:
        return (1.0, 1.0, 1.0, 1.0)
    return tuple(sum(c[i] for c in items) / len(items) for i in range(4))  # type: ignore[return-value]
