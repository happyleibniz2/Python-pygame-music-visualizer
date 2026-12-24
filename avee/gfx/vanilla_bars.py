"""Pure CPU port of vanilla Avee SegmentElement + SegmentRenderer geometry.

All quads are produced in the reverse-engineered Java renderer's top-left pixel
coordinate system and converted to OpenGL bottom-left coordinates only in
:func:`quads_to_vertices`.  This module deliberately avoids pygame/OpenGL
imports so the exact geometry can be unit-tested headlessly.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from avee.gfx.layout import (
    eval_measure,
    measure_draw_rect,
    measure_draw_rect_center_local,
    measure_draw_rot,
    parse_bool,
)
from avee.gfx.paths import VanillaPath, sample_vanilla_path, vanilla_shape_name
from avee.util.colors import vanilla_cycle_color

RGBA = tuple[float, float, float, float]
Point = tuple[float, float]

_EPSILON = 1.1920929e-7

RENDERER_NAMES = {
    "bars": "Bars",
    "bar": "Bars",
    "round": "RoundBars",
    "roundbars": "RoundBars",
    "round_bars": "RoundBars",
    "roundbar": "RoundBars",
    "sharp": "SharpBars",
    "sharpbars": "SharpBars",
    "sharp_bars": "SharpBars",
    "sharpbar": "SharpBars",
    "line": "Line",
    "none": "None",
    "": "None",
}


@dataclass(slots=True)
class VanillaQuad:
    """One quad in BufferRenderer corner order ``(p0, p1, p2, p3)``.

    Corners are ``(x, y)`` in top-left pixel coordinates.  Colors are per
    corner RGBA floats.  BufferRenderer triangulates the quad as
    ``(p2, p0, p3)`` and ``(p3, p0, p1)``.
    """

    corners: tuple[Point, Point, Point, Point]
    colors: tuple[RGBA, RGBA, RGBA, RGBA]

    def triangles(self) -> tuple[tuple[Point, Point, Point], tuple[Point, Point, Point]]:
        p0, p1, p2, p3 = self.corners
        return ((p2, p0, p3), (p3, p0, p1))

    def bounds(self) -> tuple[float, float, float, float]:
        xs = [p[0] for p in self.corners]
        ys = [p[1] for p in self.corners]
        return (min(xs), min(ys), max(xs), max(ys))


@dataclass(slots=True)
class VanillaDescriptor:
    x: float
    y: float
    vx: float
    vy: float
    height: float
    last_index: int
    next_index: int


def unwrap_value(value):
    if isinstance(value, dict) and "v" in value and not isinstance(value["v"], (dict, list)):
        return unwrap_value(value["v"])
    return value


def unwrap_config(value):
    """Recursively unwrap ``{"v": ...}`` wrappers used by raw Avee JSON.

    A wrapper may carry child properties alongside its scalar ``v`` (for
    example ``ShapePath`` has ``v``, ``radius`` and ``gap``); in that case the
    dict is kept and only its values are unwrapped.
    """
    if isinstance(value, dict):
        if "v" in value and not isinstance(value["v"], (dict, list)):
            extra = set(value) - {"v", "t", "o", "tag"}
            if not extra:
                return unwrap_value(value["v"])
            result = {
                key: unwrap_config(item)
                for key, item in value.items()
                if key not in {"t", "o", "tag"}
            }
            return result
        return {
            key: unwrap_config(item)
            for key, item in value.items()
            if key not in {"t", "o", "tag"}
        }
    if isinstance(value, list):
        return [unwrap_config(item) for item in value]
    return value


def resolve_renderer_name(value) -> str:
    text = str(unwrap_value(value) or "Bars").strip()
    return RENDERER_NAMES.get(text.casefold(), RENDERER_NAMES.get(text.lower(), "Bars"))


def _segment_config(raw, default_type: str = "None") -> dict:
    if not isinstance(raw, dict):
        return {"renderer": resolve_renderer_name(default_type)}
    raw = dict(raw)
    type_value = raw.get("v", raw.get("renderer", raw.get("type", default_type)))
    cfg = {
        key: unwrap_config(value)
        for key, value in raw.items()
        if key not in {"v", "t", "o", "tag", "renderer", "type"}
    }
    cfg["renderer"] = resolve_renderer_name(type_value)
    return cfg


def vanilla_segment_configs(config: dict) -> list[dict]:
    segments = config.get("segments")
    if isinstance(segments, list) and segments:
        result = []
        for raw in segments:
            if not isinstance(raw, dict):
                continue
            if raw.get("visible", True) is False:
                continue
            seg = _segment_config(raw, "Bars")
            if "renderer" not in raw and "v" not in raw and "type" not in raw:
                # legacy segments default to "bars" (normalized to Bars above)
                seg["renderer"] = "Bars"
            result.append(seg)
        return result
    result = []
    if "Segment1" in config:
        seg = _segment_config(config.get("Segment1"), "None")
        if seg["renderer"] != "None":
            result.append(seg)
    if "Segment2" in config:
        seg = _segment_config(config.get("Segment2"), "None")
        if seg["renderer"] != "None":
            result.append(seg)
    if not result:
        result.append({"renderer": "Bars"})
    return result


def is_vanilla_bars_config(config: dict) -> bool:
    if parse_bool(config.get("vanilla", False)):
        return True
    vanilla_keys = {
        "heightScale",
        "minHeightScale",
        "maxHeightScale",
        "height_scale",
        "min_height_scale",
        "max_height_scale",
        "ShapePath",
        "Segment1",
        "Segment2",
        "flipInput",
        "alignmentPosition",
        "anchorX",
        "anchorY",
        "scaleIsUniform",
        "measureRot",
        "MeasurePos",
        "colorBlendOffset",
        "color_blend_offset",
        "blendMode",
    }
    if any(key in config for key in vanilla_keys):
        return True
    path_cfg = config.get("path") or {}
    if isinstance(path_cfg, dict):
        shape = str(path_cfg.get("shape", path_cfg.get("v", ""))).strip()
        if shape in {"Circle", "HorizontalLine", "SidedPolygon", "Letter", "Vortex"}:
            return True
    segments = config.get("segments")
    if isinstance(segments, list):
        for segment in segments:
            if not isinstance(segment, dict):
                continue
            name = str(segment.get("renderer", segment.get("v", ""))).strip()
            if name in {"Bars", "RoundBars", "SharpBars", "Line", "None"}:
                return True
    return False


def _java_round(value: float) -> int:
    return int(math.floor(float(value) + 0.5))


def _signum(value: float) -> float:
    if value > 0.0:
        return 1.0
    if value < 0.0:
        return -1.0
    return 0.0


def _sign_nonzero(value: float) -> float:
    return -1.0 if value < 0.0 else 1.0


def _normalize_safe(x: float, y: float) -> Point:
    length = math.sqrt(x * x + y * y)
    if length == 0.0:
        length = _EPSILON
    return (x / length, y / length)


def _normalize_raw(x: float, y: float) -> Point:
    length = math.sqrt(x * x + y * y)
    if length == 0.0:
        return (math.nan, math.nan)
    return (x / length, y / length)


def _path_config(element_cfg: dict) -> dict:
    raw = element_cfg.get("ShapePath")
    if raw is None:
        raw = element_cfg.get("path") or {}
    cfg = unwrap_config(raw) if isinstance(raw, dict) else {}
    if not isinstance(cfg, dict):
        cfg = {}
    cfg = dict(cfg)
    raw_name = raw.get("v") if isinstance(raw, dict) and "v" in raw else None
    if isinstance(raw_name, str) and raw_name:
        cfg["vanilla_shape"] = raw_name
    elif "shape" not in cfg and "vanilla_shape" not in cfg:
        cfg["vanilla_shape"] = "Circle"
    # Some legacy configs nest path params under path while vanilla has path names.
    if not cfg.get("vanilla_shape") and "shape" in cfg:
        cfg["vanilla_shape"] = vanilla_shape_name(cfg)
    cfg.pop("v", None)
    return cfg


def _color_at(segment: dict, index: int, count: int, max_blend: float) -> RGBA:
    color_from = segment.get("colorFrom", segment.get("color_from", -1))
    color_to = segment.get("colorTo", segment.get("color_to", -1))
    opacity = float(segment.get("opacity", 1.0))
    color = vanilla_cycle_color(color_from, color_to, index, count, max_blend)
    if opacity != 1.0:
        color = (color[0], color[1], color[2], max(0.0, min(1.0, color[3] * opacity)))
    return color


def _append_solid(
    quads: list[VanillaQuad],
    corners: tuple[Point, Point, Point, Point],
    color: RGBA,
) -> None:
    quads.append(VanillaQuad(corners=corners, colors=(color, color, color, color)))


def _render_bars(
    segment: dict,
    descs: list[VanillaDescriptor],
    path_length: float,
    max_blend: float,
) -> list[VanillaQuad]:
    count = len(descs)
    bar_width = float(segment.get("barWidth", segment.get("bar_width", 0.5)))
    mirror = parse_bool(segment.get("mirror", False))
    affected = parse_bool(segment.get("barWidthAffectedByShape", segment.get("bar_width_affected_by_shape", False)))
    fixed = float(segment.get("fixedHeight", segment.get("fixed_height", 0.0)))
    use_fixed = abs(fixed) > 0.01
    multiplier = float(segment.get("barHeightMultiplier", segment.get("bar_height_multiplier", 1.0)))
    round_half = _java_round((path_length * 0.5) / (count + 1)) * bar_width

    quads: list[VanillaQuad] = []
    for index, desc in enumerate(descs):
        last = descs[desc.last_index] if desc.last_index >= 0 else desc
        nxt = descs[desc.next_index] if desc.next_index >= 0 else desc
        color = _color_at(segment, index, count, max_blend)

        x, y = desc.x, desc.y
        f15 = desc.height * -2.0 * 0.5
        height_sign = _sign_nonzero(f15)
        f16 = f15 * multiplier
        if mirror:
            x -= desc.vx * f16
            y -= desc.vy * f16
            f16 *= 2.0

        ccwx = -desc.vy * round_half + x
        ccwy = desc.vx * round_half + y
        cwx = desc.vy * round_half + x
        cwy = -desc.vx * round_half + y

        if affected:
            last_vec = _normalize_safe(desc.vx + last.vx, desc.vy + last.vy)
            next_vec = _normalize_safe(desc.vx + nxt.vx, desc.vy + nxt.vy)
            f4 = last_vec[0] * f16 + ccwx
            f5 = last_vec[1] * f16 + ccwy
            f7 = next_vec[0] * f16 + cwx
            f8 = next_vec[1]
        else:
            f4 = desc.vx * f16 + ccwx
            f5 = desc.vy * f16 + ccwy
            f7 = desc.vx * f16 + cwx
            f8 = desc.vy
        f17 = f8 * f16 + cwy

        if use_fixed:
            f9 = f4 + desc.vx * height_sign * fixed
            f10 = f5 + desc.vy * height_sign * fixed
            f11 = f7 + desc.vx * height_sign * fixed
            f12 = f17 + desc.vy * height_sign * fixed
        else:
            f9 = ccwx
            f10 = ccwy
            f11 = cwx
            f12 = cwy
        _append_solid(quads, ((f4, f5), (f7, f17), (f9, f10), (f11, f12)), color)
    return quads


def _render_round_bars(
    segment: dict,
    descs: list[VanillaDescriptor],
    path_length: float,
    max_blend: float,
) -> list[VanillaQuad]:
    count = len(descs)
    bar_width = float(segment.get("barWidth", segment.get("bar_width", 0.5)))
    mirror = parse_bool(segment.get("mirror", False))
    affected = parse_bool(segment.get("barWidthAffectedByShape", segment.get("bar_width_affected_by_shape", False)))
    fixed = float(segment.get("fixedHeight", segment.get("fixed_height", 0.0)))
    use_fixed = abs(fixed) > 0.01
    multiplier = float(segment.get("barHeightMultiplier", segment.get("bar_height_multiplier", 1.0)))
    round_half = _java_round((path_length * 0.5) / (count + 1)) * bar_width

    quads: list[VanillaQuad] = []
    for index, desc in enumerate(descs):
        last = descs[desc.last_index] if desc.last_index >= 0 else desc
        nxt = descs[desc.next_index] if desc.next_index >= 0 else desc
        color = _color_at(segment, index, count, max_blend)

        x, y = desc.x, desc.y
        f18 = desc.height * -2.0 * 0.5
        height_sign = _signum(f18)
        f19 = f18 * multiplier
        if mirror:
            x -= desc.vx * f19
            y -= desc.vy * f19
            f19 *= 2.0

        ccwx = -desc.vy * round_half + x
        ccwy = desc.vx * round_half + y
        cwx = desc.vy * round_half + x
        cwy = -desc.vx * round_half + y

        if affected:
            last_vec = _normalize_safe(desc.vx + last.vx, desc.vy + last.vy)
            next_vec = _normalize_safe(desc.vx + nxt.vx, desc.vy + nxt.vy)
            f20 = last_vec[0] * f19 + ccwx
            f21 = last_vec[1] * f19 + ccwy
            f22 = next_vec[0] * f19 + cwx
            f23 = next_vec[1] * f19 + cwy
            f24 = -(math.hypot(f20 - f22, f21 - f23) * 0.5)
            f6 = last_vec[0] * f24 + f20
            f11 = last_vec[1] * f24 + f21
            f7 = next_vec[0] * f24 + f22
            f8 = next_vec[1] * f24 + f23
            f4, f5 = f20, f21
            f9, f10 = f22, f23
        else:
            f4 = desc.vx * f19 + ccwx
            f5 = desc.vy * f19 + ccwy
            f27 = desc.vx * f19 + cwx
            f28 = desc.vy * f19 + cwy
            f29 = -round_half
            f6 = desc.vx * f29 + f4
            f11 = desc.vy * f29 + f5
            f7 = desc.vx * f29 + f27
            f8 = desc.vy * f29 + f28
            f9, f10 = f27, f28

        if use_fixed:
            top_ccw = (
                f4 + desc.vx * height_sign * fixed,
                f5 + desc.vy * height_sign * fixed,
            )
            top_cw = (
                f9 + desc.vx * height_sign * fixed,
                f10 + desc.vy * height_sign * fixed,
            )
        else:
            top_ccw = (ccwx, ccwy)
            top_cw = (cwx, cwy)

        if abs(round_half) > 0.01:
            _append_solid(quads, ((f6, f11), (f7, f8), (f4, f5), (f9, f10)), color)
            _append_solid(quads, ((f4, f5), (f9, f10), top_ccw, top_cw), color)
            cap_top_0 = (desc.vx * round_half + top_ccw[0], desc.vy * round_half + top_ccw[1])
            cap_top_1 = (desc.vx * round_half + top_cw[0], desc.vy * round_half + top_cw[1])
            _append_solid(quads, (top_ccw, top_cw, cap_top_0, cap_top_1), color)
        else:
            _append_solid(quads, ((f4, f5), (f9, f10), top_ccw, top_cw), color)
    return quads


def _render_sharp_bars(
    segment: dict,
    descs: list[VanillaDescriptor],
    path_length: float,
    max_blend: float,
) -> list[VanillaQuad]:
    count = len(descs)
    bar_width = float(segment.get("barWidth", segment.get("bar_width", 0.5)))
    mirror = parse_bool(segment.get("mirror", False))
    fixed = float(segment.get("fixedHeight", segment.get("fixed_height", 0.0)))
    use_fixed = abs(fixed) > 0.01
    multiplier = float(segment.get("barHeightMultiplier", segment.get("bar_height_multiplier", 1.0)))
    round_half = _java_round(path_length / (count + 1)) * bar_width

    quads: list[VanillaQuad] = []
    for index, desc in enumerate(descs):
        if desc.last_index < 0:
            continue
        last = descs[desc.last_index]
        color = _color_at(segment, index, count, max_blend)
        f14 = last.height * -2.0 * 0.5 * multiplier
        f15 = desc.height * -2.0 * 0.5 * multiplier
        point_x, point_y = desc.x, desc.y
        if mirror:
            point_x -= desc.vx * f15
            point_y -= desc.vy * f15
            f14 *= 2.0
            f15 *= 2.0

        ccwx = -desc.vy * round_half + point_x
        ccwy = desc.vx * round_half + point_y
        cwx = desc.vy * round_half + point_x
        cwy = -desc.vx * round_half + point_y

        if f14 < 0.0:
            f6 = ccwx
            ccw_y = desc.vy * f14 + ccwy
            f5 = desc.vx * f14 + f6
            f4 = ccwy
        else:
            f16 = desc.vx * f14 + ccwx
            f4 = desc.vy * f14 + ccwy
            f5 = ccwx
            f6 = f16
            ccw_y = ccwy

        if f15 < 0.0:
            f9 = cwx
            cw_y = desc.vy * f15 + cwy
            f8 = desc.vx * f15 + f9
            f7 = cwy
        else:
            f17 = desc.vx * f15 + cwx
            f7 = desc.vy * f15 + cwy
            f8 = cwx
            f9 = f17
            cw_y = cwy

        corner0 = (f5, ccw_y)
        corner1 = (f8, cw_y)
        if use_fixed:
            height_sign = _signum(f15)
            extension = (
                desc.vx * height_sign * fixed,
                desc.vy * height_sign * fixed,
            )
            corner2 = (corner0[0] + extension[0], corner0[1] + extension[1])
            corner3 = (corner1[0] + extension[0], corner1[1] + extension[1])
        else:
            corner2 = (f6, f4)
            corner3 = (f9, f7)
        _append_solid(quads, (corner0, corner1, corner2, corner3), color)
    return quads


@dataclass(slots=True)
class _LineEntry:
    desc: VanillaDescriptor
    render1: Point
    render2: Point
    value: Point
    value_at_index0: bool


def _render_line(
    segment: dict,
    descs: list[VanillaDescriptor],
    path_length: float,
    max_blend: float,
) -> list[VanillaQuad]:
    count = len(descs)
    mirror = parse_bool(segment.get("mirror", False))
    flip_every_other = parse_bool(segment.get("flipEveryOther", segment.get("flip_every_other", False)))
    fixed = float(segment.get("fixedHeight", segment.get("fixed_height", 0.0)))
    use_fixed = abs(fixed) > 0.01
    multiplier = float(segment.get("barHeightMultiplier", segment.get("bar_height_multiplier", 1.0)))
    round_half = _java_round(path_length / (count + 1)) * 0.5

    entries: list[_LineEntry] = []
    for index, desc in enumerate(descs):
        last = descs[desc.last_index] if desc.last_index >= 0 else desc
        current_height = desc.height
        last_height = last.height
        if flip_every_other:
            if index % 2 == 0:
                current_height = -current_height
            else:
                last_height = -last_height

        last_x, last_y = last.x, last.y
        point_x, point_y = desc.x, desc.y
        f7 = last_height * -2.0 * 0.5 * multiplier
        f8 = current_height * -2.0 * 0.5 * multiplier
        if mirror:
            last_x -= last.vx * f7
            last_y -= last.vy * f7
            point_x -= desc.vx * f8
            point_y -= desc.vy * f8
            f8 *= 2.0

        if (fixed > 0.0) if use_fixed else (f8 < 0.0):
            x3, y3 = point_x, point_y
            x1 = desc.vx * f8 + x3
            y1 = desc.vy * f8 + y3
            value_at_index0 = True
            value = (x1, y1)
            tmp1 = (x1, y1)
            tmp2 = (x3, y3)
        else:
            x1, y1 = point_x, point_y
            x3 = desc.vx * f8 + x1
            y3 = desc.vy * f8 + y1
            value_at_index0 = False
            value = (x3, y3)
            tmp1 = (x1, y1)
            tmp2 = (x3, y3)
        entries.append(
            _LineEntry(
                desc=desc,
                render1=tmp1,
                render2=tmp2,
                value=value,
                value_at_index0=value_at_index0,
            )
        )

    if use_fixed:
        for entry in entries:
            desc = entry.desc
            if desc.next_index < 0:
                normal2 = (0.0, 0.0)
            else:
                nxt = descs[desc.next_index]
                normal2 = _normalize_raw(
                    -(nxt_entry_value_y(entries, desc.next_index) - entry.value[1]),
                    nxt_entry_value_x(entries, desc.next_index) - entry.value[0],
                )
                del nxt
            if desc.last_index < 0:
                offset = (normal2[0] * fixed, normal2[1] * fixed)
            else:
                last_entry = entries[desc.last_index]
                normal1 = _normalize_raw(
                    -(entry.value[1] - last_entry.value[1]),
                    entry.value[0] - last_entry.value[0],
                )
                middle = _normalize_raw(normal1[0] + normal2[0], normal1[1] + normal2[1])
                neg_normal1 = (-normal1[0], -normal1[1])
                scale = fixed / max(abs(middle[0] * neg_normal1[0] + middle[1] * neg_normal1[1]), 0.25)
                offset = (middle[0] * scale, middle[1] * scale)

            if entry.value_at_index0:
                entry.render2 = (entry.value[0] + offset[0], entry.value[1] + offset[1])
            else:
                entry.render1 = (entry.value[0] + offset[0], entry.value[1] + offset[1])

    quads: list[VanillaQuad] = []
    for index, entry in enumerate(entries):
        desc = entry.desc
        if desc.last_index < 0:
            continue
        last_entry = entries[desc.last_index]
        current_color = _color_at(segment, index, count, max_blend)
        last_color = _color_at(segment, desc.last_index, count, max_blend)
        corners = (last_entry.render1, entry.render1, last_entry.render2, entry.render2)
        colors = (last_color, current_color, last_color, current_color)
        quads.append(VanillaQuad(corners=corners, colors=colors))
    return quads


def nxt_entry_value_x(entries: list[_LineEntry], index: int) -> float:
    return entries[index].value[0]


def nxt_entry_value_y(entries: list[_LineEntry], index: int) -> float:
    return entries[index].value[1]


def build_vanilla_descriptors(
    element_cfg: dict,
    bars,
    viewport: tuple[int, int],
    state=None,
    title: str = "A",
) -> tuple[VanillaPath, list[VanillaDescriptor], float]:
    """Build SegmentElement draw descriptors exactly like Java's render()."""
    width, height = int(viewport[0]), int(viewport[1])
    viewport_tuple = (width, height)
    values = np.asarray(bars, dtype=np.float64).reshape(-1)
    count = len(values)
    if count < 1:
        return (
            VanillaPath(
                positions=np.zeros((0, 2), dtype=np.float32),
                vectors=np.zeros((0, 2), dtype=np.float32),
                tangents=np.zeros((0, 2), dtype=np.float32),
                path_length=0.0,
                preferred_count=0,
                last_indices=np.zeros(0, dtype=np.int32),
                next_indices=np.zeros(0, dtype=np.int32),
            ),
            [],
            0.0,
        )

    rect = measure_draw_rect(element_cfg, viewport_tuple)
    pivot_rect = measure_draw_rect_center_local(element_cfg, viewport_tuple)
    pivot = (pivot_rect.cx, pivot_rect.cy)
    turns = measure_draw_rot(element_cfg, state)
    path_cfg = _path_config(element_cfg)
    flip_input = parse_bool(element_cfg.get("flipInput", element_cfg.get("flip_input", False)))
    path = sample_vanilla_path(
        path_cfg,
        count,
        rect,
        rotation_turns=0.0,
        pivot=pivot,
        flip_input=flip_input,
        title=title,
    )

    angle = turns * math.tau
    positions = path.positions.astype(np.float64)
    vectors = path.vectors.astype(np.float64)
    if turns % 1.0:
        c, s = math.cos(angle), math.sin(angle)
        dx = positions[:, 0] - pivot[0]
        dy = positions[:, 1] - pivot[1]
        rotated = np.empty_like(positions)
        rotated[:, 0] = pivot[0] + dx * c - dy * s
        rotated[:, 1] = pivot[1] + dx * s + dy * c
        positions = rotated
        rvx = vectors[:, 0] * c - vectors[:, 1] * s
        rvy = vectors[:, 0] * s + vectors[:, 1] * c
        vectors = np.stack([rvx, rvy], axis=1)

    # NaN vectors fall back to (1, 0), matching SegmentElement.render().
    bad = np.isnan(vectors[:, 0])
    vectors[bad] = (1.0, 0.0)

    min_dim = float(min(width, height))
    height_scale = float(unwrap_value(element_cfg.get("heightScale", element_cfg.get("height_scale", 3.0))))
    min_height_scale = float(
        unwrap_value(element_cfg.get("minHeightScale", element_cfg.get("min_height_scale", 0.009)))
    )
    max_height_scale = float(
        unwrap_value(element_cfg.get("maxHeightScale", element_cfg.get("max_height_scale", 1.0)))
    )
    scale3 = height_scale * min_dim * 0.002
    max_scale = max_height_scale * min_dim
    min_scale = min_height_scale * min_dim
    signum = _signum(scale3)
    abs_scale = abs(scale3)

    blend_value = element_cfg.get("colorBlendOffset", element_cfg.get("color_blend_offset", 0.0))
    blend_value = unwrap_value(blend_value)
    blend = eval_measure(blend_value, state, 0.0, default=0.0)
    max_blend = max(0.0, min(1.0, float(blend)))

    last_indices = path.last_indices.astype(np.int32)
    next_indices = path.next_indices.astype(np.int32)
    descs: list[VanillaDescriptor] = []
    for i in range(count):
        height_value = min(float(values[i]) * abs_scale, max_scale) * signum + min_scale
        descs.append(
            VanillaDescriptor(
                x=float(positions[i, 0]),
                y=float(positions[i, 1]),
                vx=float(vectors[i, 0]),
                vy=float(vectors[i, 1]),
                height=float(height_value),
                last_index=int(last_indices[i]),
                next_index=int(next_indices[i]),
            )
        )
    return path, descs, max_blend


def build_vanilla_quads(
    element_cfg: dict,
    bars,
    viewport: tuple[int, int],
    state=None,
    title: str = "A",
) -> list[VanillaQuad]:
    """Return all vanilla segment quads in top-left pixel coordinates."""
    path, descs, max_blend = build_vanilla_descriptors(element_cfg, bars, viewport, state, title)
    if not descs:
        return []
    quads: list[VanillaQuad] = []
    for segment in vanilla_segment_configs(element_cfg):
        renderer = segment.get("renderer", "Bars")
        if renderer == "None":
            continue
        if renderer == "Bars":
            quads.extend(_render_bars(segment, descs, path.path_length, max_blend))
        elif renderer == "RoundBars":
            quads.extend(_render_round_bars(segment, descs, path.path_length, max_blend))
        elif renderer == "SharpBars":
            quads.extend(_render_sharp_bars(segment, descs, path.path_length, max_blend))
        elif renderer == "Line":
            quads.extend(_render_line(segment, descs, path.path_length, max_blend))
    return quads


def quads_to_vertices(quads: list[VanillaQuad], viewport_height: float) -> np.ndarray:
    """Triangulate quads into interleaved ``[x, y, r, g, b, a]`` GL vertices."""
    if not quads:
        return np.zeros((0, 6), dtype=np.float32)
    height = float(viewport_height)
    vertices = np.empty((len(quads) * 6, 6), dtype=np.float32)
    row = 0
    for quad in quads:
        p0, p1, p2, p3 = quad.corners
        c0, c1, c2, c3 = quad.colors
        triangles = (
            (p2, p0, p3),
            (p3, p0, p1),
        )
        color_order = (
            (c2, c0, c3),
            (c3, c0, c1),
        )
        for triangle, colors in zip(triangles, color_order):
            for (x, y), color in zip(triangle, colors):
                vertices[row, 0] = x
                vertices[row, 1] = height - y
                vertices[row, 2:6] = color
                row += 1
    return vertices
