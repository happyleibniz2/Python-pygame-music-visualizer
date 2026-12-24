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


def rgba_to_hsla360(color: Sequence[float]) -> tuple[float, float, float, float]:
    """Port of Avee GraphicsUtils/RGBToHSL: hue is degrees (0..360)."""
    r = clamp01(float(color[0]))
    g = clamp01(float(color[1]))
    b = clamp01(float(color[2]))
    a = clamp01(float(color[3]) if len(color) > 3 else 1.0)
    hi = max(r, g, b)
    lo = min(r, g, b)
    delta = hi - lo
    light = (hi + lo) * 0.5
    if hi == lo:
        hue = 0.0
        sat = 0.0
    else:
        if hi == r:
            hue = ((g - b) / delta) % 6.0
        elif hi == g:
            hue = ((b - r) / delta) + 2.0
        else:
            hue = 4.0 + ((r - g) / delta)
        sat = delta / max(1e-8, 1.0 - abs((2.0 * light) - 1.0))
    hue = (hue * 60.0) % 360.0
    return (hue, clamp01(sat), clamp01(light), a)


def hsla360_to_rgba(color: Sequence[float]) -> RGBA:
    """Convert (hue degrees, saturation, lightness, alpha) to RGBA floats."""
    hue = float(color[0]) % 360.0
    sat = clamp01(float(color[1]))
    light = clamp01(float(color[2]))
    alpha = clamp01(float(color[3]) if len(color) > 3 else 1.0)
    chroma = (1.0 - abs((light * 2.0) - 1.0)) * sat
    base = light - (0.5 * chroma)
    h60 = hue / 60.0
    x = (1.0 - abs((h60 % 2.0) - 1.0)) * chroma
    sector = int(hue) // 60
    if sector == 0:
        r, g, b = chroma, x, 0.0
    elif sector == 1:
        r, g, b = x, chroma, 0.0
    elif sector == 2:
        r, g, b = 0.0, chroma, x
    elif sector == 3:
        r, g, b = 0.0, x, chroma
    elif sector == 4:
        r, g, b = x, 0.0, chroma
    else:
        r, g, b = chroma, 0.0, x
    return (clamp01(r + base), clamp01(g + base), clamp01(b + base), alpha)


def color_to_hsla360(value: str | Sequence[float] | int | None) -> tuple[float, float, float, float]:
    """Parse a vanilla/legacy colour value into HSLA360."""
    if isinstance(value, int):
        r = ((value >> 16) & 255) / 255.0
        g = ((value >> 8) & 255) / 255.0
        b = (value & 255) / 255.0
        a = ((value >> 24) & 255) / 255.0
        return rgba_to_hsla360((r, g, b, a))
    if isinstance(value, str) and " " in value.strip() and not value.strip().startswith("#"):
        parts = [float(part) for part in value.replace(",", " ").split()]
        if len(parts) == 4:
            # Preset JSON stores some colours as normalized RGBA strings.
            return rgba_to_hsla360(parts)
    if isinstance(value, (list, tuple)) and len(value) == 4 and all(isinstance(v, (int, float)) for v in value):
        # Heuristic: ints > 1 are byte RGBA; otherwise normalized RGBA.
        if all(float(v) <= 1.0 for v in value):
            return rgba_to_hsla360(value)
        return rgba_to_hsla360(hex_to_rgba(value))
    return rgba_to_hsla360(hex_to_rgba(value))


def lerp_hsla(a: Sequence[float], b: Sequence[float], t: float) -> tuple[float, float, float, float]:
    """Avee's Utils.lerpHsla performs component-wise linear interpolation."""
    t = clamp01(t)
    inv = 1.0 - t
    return (
        float(a[0]) * inv + float(b[0]) * t,
        float(a[1]) * inv + float(b[1]) * t,
        float(a[2]) * inv + float(b[2]) * t,
        float(a[3]) * inv + float(b[3]) * t,
    )


def vanilla_cycle_color(
    color_from,
    color_to,
    index: float,
    count: int,
    blend_offset: float = 0.0,
    opacity: float = 1.0,
) -> RGBA:
    """Port of SegmentRendererBase.getBarColorBase."""
    from avee.util.colors import color_to_hsla360, hsla360_to_rgba, lerp_hsla

    start = color_to_hsla360(color_from)
    end = color_to_hsla360(color_to)
    f2 = float(index) / max(1, int(count))
    f3 = (f2 + (10.0 - float(blend_offset))) % 1.0
    if f3 <= 0.5:
        mixed = lerp_hsla(start, end, f3 * 2.0)
    else:
        mixed = lerp_hsla(end, start, (f3 - 0.5) * 2.0)
    result = hsla360_to_rgba(mixed)
    return (result[0], result[1], result[2], clamp01(result[3] * opacity))


def parse_vanilla_color(value, default: str = "#FFFFFF") -> RGBA:
    """Parse preset colour shorthand (hex, RGBA arrays, space vectors, ARGB int)."""
    if value is None:
        return hex_to_rgba(default)
    if isinstance(value, int):
        r = ((value >> 16) & 255) / 255.0
        g = ((value >> 8) & 255) / 255.0
        b = (value & 255) / 255.0
        a = ((value >> 24) & 255) / 255.0
        return (r, g, b, a)
    if isinstance(value, str):
        text = value.strip()
        if text.startswith("#"):
            return hex_to_rgba(text)
        parts = text.replace(",", " ").split()
        if len(parts) in (3, 4):
            try:
                nums = [float(part) for part in parts]
            except ValueError:
                return hex_to_rgba(text)
            if len(nums) == 3:
                nums.append(1.0)
            return hex_to_rgba(nums)
        return hex_to_rgba(text)
    return hex_to_rgba(value)


def lerp_rgba(a: Sequence[float], b: Sequence[float], t: float) -> RGBA:
    return lerp_color(a, b, t)
