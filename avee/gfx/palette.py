"""Cover palette extraction and deterministic generated palettes."""

from __future__ import annotations

import hashlib

import numpy as np

from avee.util.colors import RGBA, hsv_to_rgb, luminance, vibrance


def default_palette(seed: str) -> list[RGBA]:
    digest = hashlib.sha256((seed or "avee").encode("utf-8", "ignore")).digest()
    hue = digest[0] / 255.0
    return [
        hsv_to_rgb(hue, 0.72, 0.95),
        hsv_to_rgb(hue + 0.12, 0.65, 0.85),
        hsv_to_rgb(hue + 0.52, 0.55, 0.75),
        hsv_to_rgb(hue + 0.32, 0.35, 0.35),
    ]


def extract_palette(surface, count: int = 4) -> list[RGBA]:
    """Extract a small deterministic palette from a pygame surface using k-means."""
    if surface is None:
        return default_palette("avee")
    import pygame

    try:
        small = pygame.transform.smoothscale(surface, (48, 48))
        pixels = pygame.surfarray.array3d(small).reshape(-1, 3).astype(np.float32) / 255.0
    except (pygame.error, ValueError):
        return default_palette("avee")
    if len(pixels) == 0:
        return default_palette("avee")

    lum = pixels @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    keep = (lum > 0.04) & (lum < 0.96)
    if np.count_nonzero(keep) >= 32:
        pixels = pixels[keep]
        lum = lum[keep]
    order = np.argsort(lum)
    pixels = pixels[order]

    count = max(2, min(int(count), len(pixels)))
    centers = pixels[np.linspace(0, len(pixels) - 1, count).astype(int)].copy()
    for _ in range(10):
        distances = np.sum((pixels[:, None, :] - centers[None, :, :]) ** 2, axis=2)
        labels = np.argmin(distances, axis=1)
        for i in range(count):
            members = pixels[labels == i]
            if len(members):
                centers[i] = members.mean(axis=0)
    colors = [(float(c[0]), float(c[1]), float(c[2]), 1.0) for c in centers]
    colors.sort(key=vibrance, reverse=True)
    return colors


def choose_accent(palette: list[RGBA]) -> RGBA:
    if not palette:
        return (0.0, 0.82, 1.0, 1.0)
    ranked = sorted(palette, key=lambda c: vibrance(c) * 0.75 + luminance(c) * 0.25, reverse=True)
    accent = ranked[0]
    h, s, v = __import__("colorsys").rgb_to_hsv(*accent[:3])
    return hsv_to_rgb(h, max(0.45, s), max(0.72, v))


def darker(color: RGBA, factor: float = 0.25) -> RGBA:
    return (color[0] * factor, color[1] * factor, color[2] * factor, 1.0)
