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
