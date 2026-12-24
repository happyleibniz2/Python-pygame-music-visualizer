"""Bar path samplers.

All non-letter paths are pure numpy and fully headless-testable. Letter outline
extraction imports pygame lazily and only runs in the human-run application.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache

import numpy as np


@dataclass(slots=True)
class PathData:
    positions: np.ndarray  # (count, 2), pixels, bottom-left origin
    normals: np.ndarray  # (count, 2), unit vectors
    tangents: np.ndarray  # (count, 2), unit vectors


def normalized_to_px(position, width: int, height: int) -> np.ndarray:
    return np.array([position[0] * width, (1.0 - position[1]) * height], dtype=np.float32)


def _unit(vectors: np.ndarray) -> np.ndarray:
    lengths = np.linalg.norm(vectors, axis=1, keepdims=True)
    return vectors / np.maximum(lengths, 1e-8)


def _from_positions(positions: np.ndarray, closed: bool = True) -> PathData:
    positions = np.asarray(positions, dtype=np.float32)
    count = len(positions)
    if closed:
        following = np.roll(positions, -1, axis=0)
        previous = np.roll(positions, 1, axis=0)
    else:
        following = np.vstack([positions[1:], positions[-1:]])
        previous = np.vstack([positions[:1], positions[:-1]])
    tangents = _unit(following - previous)
    normals = np.stack([tangents[:, 1], -tangents[:, 0]], axis=1)
    return PathData(positions=positions, normals=normals.astype(np.float32), tangents=tangents.astype(np.float32))


def _circle(cfg, count, width, height, time, center, radius):
    arc = float(cfg.get("arc", 1.0))
    arc = min(1.0, max(0.02, arc))
    rotation = math.radians(float(cfg.get("rotation", 0.0)) + float(cfg.get("spin", 0.0)) * time)
    angles = np.linspace(0.0, math.tau * arc, count, endpoint=False, dtype=np.float32) + rotation
    positions = np.empty((count, 2), dtype=np.float32)
    positions[:, 0] = center[0] + np.cos(angles) * radius
    positions[:, 1] = center[1] + np.sin(angles) * radius
    normals = np.stack([np.cos(angles), np.sin(angles)], axis=1).astype(np.float32)
    tangents = np.stack([-np.sin(angles), np.cos(angles)], axis=1).astype(np.float32)
    return PathData(positions, normals, tangents)


def _line(cfg, count, width, height, time, center, energy):
    span = float(cfg.get("span", 0.76)) * width
    xs = np.linspace(-span * 0.5, span * 0.5, count, dtype=np.float32)
    wave = float(cfg.get("wave", 0.0)) * min(width, height)
    phase = np.linspace(0.0, math.tau * float(cfg.get("waves", 2.0)), count, dtype=np.float32)
    ys = np.sin(phase + time * float(cfg.get("wave_speed", 1.6))) * wave * (0.35 + energy)
    positions = np.stack([center[0] + xs, center[1] + ys], axis=1).astype(np.float32)
    normals = np.tile(np.array([0.0, 1.0], dtype=np.float32), (count, 1))
    tangents = np.tile(np.array([1.0, 0.0], dtype=np.float32), (count, 1))
    return PathData(positions, normals, tangents)


def _polygon(cfg, count, width, height, time, center, radius):
    sides = max(3, int(cfg.get("sides", 6)))
    rotation = math.radians(float(cfg.get("rotation", 0.0)) + float(cfg.get("spin", 0.0)) * time)
    angles = np.arange(sides, dtype=np.float32) * (math.tau / sides) + rotation
    vertices = np.stack([np.cos(angles), np.sin(angles)], axis=1) * radius + center
    edges = np.roll(vertices, -1, axis=0) - vertices
    lengths = np.linalg.norm(edges, axis=1)
    perimeter = float(np.sum(lengths))
    distances = np.linspace(0.0, perimeter, count, endpoint=False, dtype=np.float32)
    cumulative = np.concatenate([[0.0], np.cumsum(lengths)])
    edge_indices = np.clip(np.searchsorted(cumulative, distances, side="right") - 1, 0, sides - 1)
    edge_start = cumulative[edge_indices]
    fractions = (distances - edge_start) / np.maximum(lengths[edge_indices], 1e-8)
    positions = vertices[edge_indices] + edges[edge_indices] * fractions[:, None]
    tangents = _unit(edges[edge_indices])
    normals = np.stack([tangents[:, 1], -tangents[:, 0]], axis=1)
    return PathData(positions.astype(np.float32), normals.astype(np.float32), tangents.astype(np.float32))


def _vortex(cfg, count, width, height, time, center, radius):
    turns = float(cfg.get("turns", 1.6))
    rotation = math.radians(float(cfg.get("rotation", 0.0)) + float(cfg.get("spin", 0.0)) * time)
    t = np.linspace(0.0, 1.0, count, dtype=np.float32)
    theta = turns * math.tau * t + rotation
    inner = float(cfg.get("inner_radius", 0.25))
    r = radius * (inner + (1.0 - inner) * t)
    positions = np.stack([center[0] + np.cos(theta) * r, center[1] + np.sin(theta) * r], axis=1)
    dr = radius * (1.0 - inner)
    dtheta = turns * math.tau
    dx = dr * np.cos(theta) - r * np.sin(theta) * dtheta
    dy = dr * np.sin(theta) + r * np.cos(theta) * dtheta
    tangents = _unit(np.stack([dx, dy], axis=1))
    normals = np.stack([tangents[:, 1], -tangents[:, 0]], axis=1)
    return PathData(positions.astype(np.float32), normals.astype(np.float32), tangents.astype(np.float32))


@lru_cache(maxsize=24)
def _letter_outline(character: str, font_size: int = 220) -> tuple[tuple[float, float], ...]:
    import pygame

    if not pygame.font.get_init():
        pygame.font.init()
    font = pygame.font.Font(None, font_size)
    mask_surface = font.render(character, True, (255, 255, 255))
    pad = 12
    canvas = pygame.Surface((mask_surface.get_width() + pad * 2, mask_surface.get_height() + pad * 2), pygame.SRCALPHA)
    canvas.blit(mask_surface, (pad, pad))
    mask = pygame.mask.from_surface(canvas)
    outline = mask.outline()
    if len(outline) < 8:
        return ()
    points = np.asarray(outline, dtype=np.float64)
    points[:, 0] -= canvas.get_width() * 0.5
    points[:, 1] = -(points[:, 1] - canvas.get_height() * 0.5)  # convert to y-up
    extent = np.max(np.abs(points))
    if extent > 0:
        points /= extent  # normalized to roughly -1..1
    return tuple((float(x), float(y)) for x, y in points)


def _resample_closed(points: np.ndarray, count: int) -> np.ndarray:
    deltas = np.diff(points, axis=0, append=points[:1])
    lengths = np.linalg.norm(deltas, axis=1)
    cumulative = np.concatenate([[0.0], np.cumsum(lengths)])
    total = cumulative[-1]
    if total <= 0:
        return np.zeros((count, 2), dtype=np.float32)
    targets = np.linspace(0.0, total, count, endpoint=False)
    indices = np.clip(np.searchsorted(cumulative, targets, side="right") - 1, 0, len(points) - 1)
    starts = cumulative[indices]
    seg_lengths = np.maximum(lengths[indices], 1e-12)
    fractions = (targets - starts) / seg_lengths
    following = (indices + 1) % len(points)
    return points[indices] + (points[following] - points[indices]) * fractions[:, None]


def _letter(cfg, count, width, height, center, radius, title):
    clean = "".join(ch for ch in (title or "A").upper() if ch.isalnum())
    character = clean[0] if clean else "A"
    raw = _letter_outline(character)
    if not raw:
        return _circle(cfg, count, width, height, 0.0, center, radius)
    outline = np.asarray(raw, dtype=np.float64) * radius
    positions = _resample_closed(outline, count).astype(np.float32)
    positions += center
    data = _from_positions(positions, closed=True)
    # Ensure bar normals point away from the glyph center.
    radial = positions - center
    flip = np.sum(data.normals * radial, axis=1) < 0.0
    data.normals[flip] *= -1.0
    return data


def sample_path(
    cfg: dict,
    count: int,
    width: int,
    height: int,
    time: float = 0.0,
    title: str = "A",
    energy: float = 0.0,
) -> PathData:
    """Sample a path configuration into positions, normals, and tangents."""
    count = max(2, int(count))
    center = normalized_to_px(cfg.get("position", [0.5, 0.5]), width, height)
    radius = float(cfg.get("radius", 0.23)) * min(width, height)
    shape = cfg.get("shape", "circle")
    if shape == "line":
        return _line(cfg, count, width, height, time, center, energy)
    if shape == "polygon":
        return _polygon(cfg, count, width, height, time, center, radius)
    if shape == "letter":
        return _letter(cfg, count, width, height, center, radius, title)
    if shape == "vortex":
        return _vortex(cfg, count, width, height, time, center, radius)
    return _circle(cfg, count, width, height, time, center, radius)


# ---------------------------------------------------------------------------
# Vanilla Avee path samplers (top-left rect coordinates, Java semantics)
# ---------------------------------------------------------------------------

@dataclass(slots=True)
class VanillaPath:
    positions: np.ndarray  # (count, 2) top-left pixel coordinates
    vectors: np.ndarray  # (count, 2) unit draw normal ("drawVec")
    tangents: np.ndarray  # (count, 2) unit path tangent
    path_length: float
    preferred_count: int
    last_indices: np.ndarray  # path index connected to previous point, -1 if none
    next_indices: np.ndarray  # next connected point index, -1 if none

    @property
    def normals(self) -> np.ndarray:
        return self.vectors


VANILLA_PATH_NAMES = {
    "circle": "Circle",
    "line": "HorizontalLine",
    "horizontalline": "HorizontalLine",
    "horizontal_line": "HorizontalLine",
    "polygon": "SidedPolygon",
    "sidedpolygon": "SidedPolygon",
    "sided_polygon": "SidedPolygon",
    "letter": "Letter",
    "vortex": "Vortex",
}


def vanilla_shape_name(cfg: dict) -> str:
    """Resolve legacy lowercase shape names / explicit vanilla path names."""
    explicit = cfg.get("vanilla_shape") or cfg.get("path_type") or cfg.get("type")
    if isinstance(explicit, str) and explicit:
        return VANILLA_PATH_NAMES.get(explicit.strip().lower(), explicit)
    shape = str(cfg.get("shape", "Circle"))
    return VANILLA_PATH_NAMES.get(shape.strip().lower(), shape)


def _make_vanilla_path(
    positions: np.ndarray,
    vectors: np.ndarray,
    tangents: np.ndarray,
    path_length: float,
    preferred_count: int,
    last_indices: np.ndarray,
) -> VanillaPath:
    count = len(positions)
    next_indices = np.full(count, -1, dtype=np.int32)
    for i, last in enumerate(last_indices):
        last_i = int(last)
        if last_i >= 0:
            next_indices[last_i % count] = i
    lengths = np.linalg.norm(tangents, axis=1, keepdims=True)
    tangents = tangents / np.maximum(lengths, 1e-8)
    normals_len = np.linalg.norm(vectors, axis=1, keepdims=True)
    vectors = vectors / np.maximum(normals_len, 1e-8)
    return VanillaPath(
        positions=positions.astype(np.float32),
        vectors=vectors.astype(np.float32),
        tangents=tangents.astype(np.float32),
        path_length=float(path_length),
        preferred_count=int(preferred_count),
        last_indices=last_indices.astype(np.int32),
        next_indices=next_indices,
    )


def _vanilla_circle(cfg: dict, count: int, rect) -> VanillaPath:
    radius = float(cfg.get("radius", 1.0))
    gap = float(cfg.get("gap", cfg.get("topGap", 0.0)))
    i = np.arange(count, dtype=np.float64)
    flip = bool(cfg.get("flip_input", False))
    i3 = count - i if flip else i
    frac = ((i3 / count) + 0.0) * (1.0 - gap) + gap * 0.5
    d = frac * math.tau
    nx = -np.sin(d)
    ny = np.cos(d)
    f3 = min(rect.w, rect.h) * 0.5 * radius
    px = rect.cx - nx * f3
    py = rect.cy - ny * f3
    positions = np.stack([px, py], axis=1)
    vectors = np.stack([nx, ny], axis=1)
    tangents = np.stack([np.cos(d), np.sin(d)], axis=1)
    last = (i.astype(np.int32) + count - 1) % count
    length = min(rect.w, rect.h) * 0.5 * radius * math.tau * (1.0 - gap)
    preferred = max(int(length / 18.0 + 0.5), 18)
    return _make_vanilla_path(positions, vectors, tangents, length, preferred, last)


def _vanilla_sided(cfg: dict, count: int, rect) -> VanillaPath:
    radius = float(cfg.get("radius", 1.0))
    sides = max(3, int(cfg.get("sides", 3)))
    side_angle = math.tau / sides
    i = np.arange(count, dtype=np.float64)
    flip = bool(cfg.get("flip_input", False))
    frac = (count - i if flip else i) / count
    edge = np.floor(frac * sides).astype(np.int64)
    local = (frac - edge / sides) / (1.0 / sides)
    d = edge * side_angle
    d3 = d + side_angle
    d4 = (d + d3) * 0.5
    p0x, p0y = -np.sin(d), np.cos(d)
    p1x, p1y = -np.sin(d3), np.cos(d3)
    vx, vy = -np.sin(d4), np.cos(d4)
    qx = p0x + (p1x - p0x) * local
    qy = p0y + (p1y - p0y) * local
    f6 = min(rect.w, rect.h) * 0.5 * radius
    px = rect.cx - qx * f6
    py = rect.cy - qy * f6
    positions = np.stack([px, py], axis=1)
    vectors = np.stack([vx, vy], axis=1)
    tangents = np.stack([p1x - p0x, p1y - p0y], axis=1)
    last = (i.astype(np.int32) + count - 1) % count
    length = side_angle * sides * radius * min(rect.w, rect.h) * 0.5
    return _make_vanilla_path(positions, vectors, tangents, length, sides, last)


def _vanilla_horizontal_line(cfg: dict, count: int, rect) -> VanillaPath:
    width2 = rect.left + rect.w / count
    spacing = max(1.0, round((rect.w - (rect.w / count) * 2.0) / count))
    i = np.arange(count, dtype=np.float64)
    flip = bool(cfg.get("flip_input", False))
    i3 = count - i if flip else i
    xs = (rect.w - count * spacing) * 0.5 + width2 + spacing * i3
    ys = np.full(count, rect.cy, dtype=np.float64)
    positions = np.stack([xs, ys], axis=1)
    vectors = np.tile(np.array([0.0, 1.0], dtype=np.float64), (count, 1))
    tangents = np.tile(np.array([1.0, 0.0], dtype=np.float64), (count, 1))
    last = np.arange(count, dtype=np.int32) - 1
    length = rect.w - (rect.w / count) * 2.0
    return _make_vanilla_path(positions, vectors, tangents, length, 2, last)


def _fallback_letter_outline(character: str) -> tuple[tuple[float, float], ...]:
    # Simple diamond/block fallback for headless callers when pygame is absent.
    return ((-0.6, -1.0), (0.6, -1.0), (1.0, 0.0), (0.6, 1.0), (-0.6, 1.0), (-1.0, 0.0))


def _vanilla_letter(cfg: dict, count: int, rect, title: str = "A") -> VanillaPath:
    radius = float(cfg.get("radius", 1.0))
    clean = "".join(ch for ch in (str(cfg.get("letter") or title or "A")).upper() if ch.isalnum())
    character = clean[0] if clean else "A"
    try:
        raw = _letter_outline(character)
    except Exception:
        raw = ()
    if not raw:
        raw = _fallback_letter_outline(character)
    outline = np.asarray(raw, dtype=np.float64)
    outline = _resample_closed(outline, count).astype(np.float64)
    scale = min(rect.w, rect.h) * 0.5 * radius
    positions = np.stack([rect.cx + outline[:, 0] * scale, rect.cy + outline[:, 1] * scale], axis=1)
    center = np.array([rect.cx, rect.cy])
    radial = positions - center
    rlen = np.maximum(np.linalg.norm(radial, axis=1, keepdims=True), 1e-8)
    vectors = radial / rlen
    # tangent from neighboring samples
    following = np.roll(positions, -1, axis=0)
    previous = np.roll(positions, 1, axis=0)
    tangents = following - previous
    deltas = np.linalg.norm(np.diff(np.vstack([positions, positions[:1]]), axis=0), axis=1)
    length = float(np.sum(deltas))
    last = (np.arange(count, dtype=np.int32) + count - 1) % count
    return _make_vanilla_path(positions, vectors, tangents, length, max(int(length / 18.0 + 0.5), 18), last)


def _vanilla_vortex(cfg: dict, count: int, rect) -> VanillaPath:
    turns = float(cfg.get("turns", 1.6))
    inner = float(cfg.get("inner_radius", 0.25))
    radius = float(cfg.get("radius", 1.0)) * min(rect.w, rect.h) * 0.5
    t = np.linspace(0.0, 1.0, count, dtype=np.float64)
    theta = turns * math.tau * t
    r = radius * (inner + (1.0 - inner) * t)
    positions = np.stack([rect.cx + np.sin(theta) * r, rect.cy - np.cos(theta) * r], axis=1)
    vectors = np.stack([-np.sin(theta), np.cos(theta)], axis=1)
    dr = radius * (1.0 - inner)
    dtheta = turns * math.tau
    tangents = np.stack([dr * np.cos(theta) - r * np.sin(theta) * dtheta, -dr * np.sin(theta) - r * np.cos(theta) * dtheta], axis=1)
    curvy = turn_length = float(np.sum(np.linalg.norm(np.diff(positions, axis=0), axis=1)))
    del turn_length
    # keep path_length finite; use arc estimate
    length = float(turns * math.pi * radius * (1.0 + inner))
    last = (np.arange(count, dtype=np.int32) + count - 1) % count
    return _make_vanilla_path(positions, vectors, tangents, length, max(int(curvy / 18.0 + 0.5), 18), last)


def sample_vanilla_path(
    path_cfg: dict,
    count: int,
    rect,
    rotation_turns: float = 0.0,
    pivot: tuple[float, float] | None = None,
    flip_input: bool = False,
    title: str = "A",
) -> VanillaPath:
    """Sample a vanilla Avee SegmentPath in top-left coordinates.

    ``rect`` is a :class:`avee.gfx.layout.Rect` (or tuple x,y,w,h) in Java's
    top-left coordinate system.  Rotation is applied exactly like
    SegmentElement: points rotate around ``pivot`` while draw vectors rotate
    around zero.
    """
    if not hasattr(rect, "w"):
        from avee.gfx.layout import Rect

        rect = Rect(*[float(v) for v in rect])
    cfg = dict(path_cfg or {})
    cfg["flip_input"] = bool(cfg.get("flip_input", False) or flip_input)
    count = max(1, int(count))
    name = vanilla_shape_name(cfg)
    if name == "Circle":
        path = _vanilla_circle(cfg, count, rect)
    elif name in {"SidedPolygon", "Polygon"}:
        path = _vanilla_sided(cfg, count, rect)
    elif name in {"HorizontalLine", "Line"}:
        path = _vanilla_horizontal_line(cfg, count, rect)
    elif name == "Letter":
        path = _vanilla_letter(cfg, count, rect, title)
    elif name == "Vortex":
        path = _vanilla_vortex(cfg, count, rect)
    else:
        # Unknown vanilla names fall back to a circle like SegmentPathFactory.
        path = _vanilla_circle(cfg, count, rect)

    turns = float(rotation_turns or 0.0)
    if turns % 1.0:
        angle = turns * math.tau
        c, s = math.cos(angle), math.sin(angle)
        if pivot is None:
            pivot = (rect.cx, rect.cy)
        dx = path.positions[:, 0] - pivot[0]
        dy = path.positions[:, 1] - pivot[1]
        positions = np.empty_like(path.positions)
        positions[:, 0] = pivot[0] + dx * c - dy * s
        positions[:, 1] = pivot[1] + dx * s + dy * c
        vx = path.vectors[:, 0] * c - path.vectors[:, 1] * s
        vy = path.vectors[:, 0] * s + path.vectors[:, 1] * c
        tx = path.tangents[:, 0] * c - path.tangents[:, 1] * s
        ty = path.tangents[:, 0] * s + path.tangents[:, 1] * c
        path = VanillaPath(
            positions=positions.astype(np.float32),
            vectors=np.stack([vx, vy], axis=1).astype(np.float32),
            tangents=np.stack([tx, ty], axis=1).astype(np.float32),
            path_length=path.path_length,
            preferred_count=path.preferred_count,
            last_indices=path.last_indices,
            next_indices=path.next_indices,
        )
    return path
