"""Avee-compatible element layout helpers (pure geometry, no GL).

Coordinates in this module follow the reverse-engineered Java renderer: the
origin is top-left, Y grows downwards.  Renderers convert to OpenGL's
bottom-left origin with :func:`rect_to_yup` / :func:`point_to_yup`.
"""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Rect:
    x: float
    y: float
    w: float
    h: float

    @property
    def left(self) -> float:
        return self.x

    @property
    def top(self) -> float:
        return self.y

    @property
    def right(self) -> float:
        return self.x + self.w

    @property
    def bottom(self) -> float:
        return self.y + self.h

    @property
    def cx(self) -> float:
        return self.x + self.w * 0.5

    @property
    def cy(self) -> float:
        return self.y + self.h * 0.5

    def center(self) -> tuple[float, float]:
        return (self.cx, self.cy)

    def as_tuple(self) -> tuple[float, float, float, float]:
        return (self.x, self.y, self.w, self.h)


ANCHOR_MODES = {"unset": 0, "na": 0, "": 0, "start": 1, "center": 2, "centre": 2, "end": 3}


def parse_anchor(value) -> int:
    if isinstance(value, (int, float)):
        return max(0, min(3, int(value)))
    return ANCHOR_MODES.get(str(value or "unset").strip().lower(), 0)


def parse_vec2(value, default=(0.5, 0.5)) -> tuple[float, float]:
    if value is None:
        return (float(default[0]), float(default[1]))
    if isinstance(value, str):
        parts = value.replace(",", " ").split()
        if len(parts) >= 2:
            try:
                return (float(parts[0]), float(parts[1]))
            except ValueError:
                return (float(default[0]), float(default[1]))
        return (float(default[0]), float(default[1]))
    try:
        return (float(value[0]), float(value[1]))
    except (TypeError, IndexError, ValueError):
        return (float(default[0]), float(default[1]))


def parse_bool(value, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "on"}
    return bool(value)


def _scale_dim(config: dict) -> tuple[tuple[float, float], bool]:
    scale = parse_vec2(config.get("scale", [1.0, 1.0]), (1.0, 1.0))
    uniform = parse_bool(config.get("scaleIsUniform", config.get("scale_is_uniform", False)))
    return scale, uniform


def _anchor_screen_x(anchor: int, width: float) -> float:
    if anchor == 2:
        return width * 0.5
    if anchor == 3:
        return width
    return 0.0


def _anchor_screen_y(anchor: int, height: float) -> float:
    if anchor == 2:
        return height * 0.5
    if anchor == 3:
        return height
    return 0.0


def measure_draw_rect(config: dict, viewport: tuple[int, int], local_pos=None) -> Rect:
    """Port of Element.measureDrawRect in top-left pixel coordinates."""
    width, height = float(viewport[0]), float(viewport[1])
    min_dim = min(width, height)
    pos = parse_vec2(config.get("position", [0.5, 0.5]), (0.5, 0.5))
    align = parse_vec2(
        local_pos if local_pos is not None else config.get("alignmentPosition", [0.5, 0.5]),
        (0.5, 0.5),
    )
    anchor_x = parse_anchor(config.get("anchorX", config.get("anchor_x", "unset")))
    anchor_y = parse_anchor(config.get("anchorY", config.get("anchor_y", "unset")))
    pos_uniform = parse_bool(config.get("positionIsUniform", config.get("position_is_uniform", False)))
    (scale_x, scale_y), uniform = _scale_dim(config)

    # meter.measureScreenScaleX/Y(f, uniform): uniform always uses minDim.
    px = scale_x * (min_dim if uniform else width)
    py = scale_y * (min_dim if uniform else height)
    pos_x = pos[0] * (min_dim if (anchor_x != 0 or pos_uniform) else width)
    pos_y = pos[1] * (min_dim if (anchor_y != 0 or pos_uniform) else height)
    screen_x = _anchor_screen_x(anchor_x, width) + pos_x
    screen_y = _anchor_screen_y(anchor_y, height) + pos_y
    left = screen_x - align[0] * px
    top = screen_y - align[1] * py
    return Rect(left, top, px, py)


def measure_draw_rect_center_local(config: dict, viewport: tuple[int, int]) -> Rect:
    """Port of Element.measureDrawRectCenterLocalPos (used as rotation pivot)."""
    return measure_draw_rect(config, viewport, local_pos=(0.5, 0.5))


def measure_draw_rot(config: dict, state=None) -> float:
    """Rotation in turns, in [0, 1).  JSON stores degrees (like vanilla)."""
    degrees = float(config.get("rotation", 0.0))
    if state is not None:
        measure = config.get("measureRot")
        if isinstance(measure, str) and measure.strip():
            degrees += eval_measure(measure, state, 0.0, default=0.0) * 360.0
    return (degrees / 360.0) % 1.0


def rotate_point(point: tuple[float, float], pivot: tuple[float, float], turns: float) -> tuple[float, float]:
    angle = turns * math.tau
    c, s = math.cos(angle), math.sin(angle)
    dx = point[0] - pivot[0]
    dy = point[1] - pivot[1]
    return (pivot[0] + dx * c - dy * s, pivot[1] + dx * s + dy * c)


def rotate_vec(vector: tuple[float, float], turns: float) -> tuple[float, float]:
    angle = turns * math.tau
    c, s = math.cos(angle), math.sin(angle)
    return (vector[0] * c - vector[1] * s, vector[0] * s + vector[1] * c)


def rect_to_yup(rect: Rect, viewport_height: float) -> tuple[float, float, float, float]:
    """Return (x, y_bottom, w, h) in bottom-left coordinates."""
    return (rect.x, float(viewport_height) - rect.y - rect.h, rect.w, rect.h)


def point_to_yup(point: tuple[float, float], viewport_height: float) -> tuple[float, float]:
    return (point[0], float(viewport_height) - point[1])


def vec_to_yup(vector: tuple[float, float]) -> tuple[float, float]:
    return (vector[0], -vector[1])


def eval_measure(value, state=None, last: float = 0.0, default: float = 0.0) -> float:
    """Evaluate a small subset of Avee's MeasuredVar strings.

    Supported: Constant, TotalTime, TotalTimeBackward, TotalTimeWhenPlaying,
    TrackPosition, Beat, PeakBarIndex, Nothing.  Numeric values pass through.
    """
    if isinstance(value, (int, float)):
        return float(value)
    if value is None:
        return float(default)
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return float(default)
        parts = text.replace(",", " ").split()
        try:
            return float(parts[0])
        except ValueError:
            pass
        name = parts[0]
        try:
            a = float(parts[1]) if len(parts) > 1 else 1.0
            b = float(parts[2]) if len(parts) > 2 else 0.0
        except ValueError:
            a, b = 1.0, 0.0
        if name == "Constant":
            return a
        if name == "Nothing":
            return 0.0
        if state is None:
            return float(last)
        time = float(getattr(state, "time", 0.0))
        if name == "TotalTime":
            return (a * time) % 1.0
        if name == "TotalTimeBackward":
            return 1.0 - ((a * time) % 1.0)
        if name == "TotalTimeWhenPlaying":
            return (a * time) % 1.0
        if name == "TrackPosition":
            duration = float(getattr(state, "duration", 0.0) or 0.0)
            ratio = float(getattr(state, "position", 0.0)) / duration if duration > 0 else 0.0
            return max(0.0, min(1.0, ratio)) * a
        if name == "Beat":
            frame = getattr(state, "frame", None)
            rms = float(getattr(frame, "rms", 0.0)) if frame is not None else 0.0
            return rms * a
        if name == "PeakBarIndex":
            peak = 0.0
            frame = getattr(state, "frame", None)
            if frame is not None:
                explicit = getattr(frame, "peak_bar_index", None)
                if explicit is not None:
                    peak = float(explicit)
                else:
                    bars = getattr(frame, "bars", None)
                    if bars is not None and len(bars) > 0:
                        import numpy as np

                        arr = np.asarray(bars)
                        peak = float(np.argmax(arr)) / max(1, len(arr))
            # Mild smoothing approximation of Interpolate.Lerp(last, peak, b).
            smoothed = peak * (1.0 - max(0.0, min(1.0, b))) + float(last) * max(0.0, min(1.0, b))
            return smoothed * a
    return float(default)


def vanilla_text_scale(font_size: float, viewport: tuple[int, int]) -> int:
    """TextElement.onCreateGLResources: fontSize * 0.14 * 0.01 * minDim."""
    min_dim = float(min(viewport))
    return max(6, min(500, int(round(float(font_size) * 0.14 * 0.01 * min_dim))))
