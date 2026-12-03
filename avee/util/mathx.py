"""Math helpers. Pure python/numpy, no pygame or OpenGL."""

from __future__ import annotations

import math


def clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return low if value < low else high if value > high else value


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def inv_lerp(a: float, b: float, value: float) -> float:
    if abs(b - a) < 1e-12:
        return 0.0
    return clamp((value - a) / (b - a))


def smoothstep(edge0: float, edge1: float, x: float) -> float:
    t = inv_lerp(edge0, edge1, x)
    return t * t * (3.0 - 2.0 * t)


def exp_damp(current: float, target: float, speed: float, dt: float) -> float:
    """Frame-rate independent exponential approach."""
    if dt <= 0.0:
        return current
    return target + (current - target) * math.exp(-max(0.0, speed) * dt)


def exp_alpha(speed: float, dt: float) -> float:
    """Blend factor for `current + (target-current)*alpha`."""
    if dt <= 0.0:
        return 0.0
    return 1.0 - math.exp(-max(0.0, speed) * dt)


def approach(current: float, target: float, amount: float) -> float:
    if current < target:
        return min(target, current + amount)
    return max(target, current - amount)


def wrap(value: float, period: float) -> float:
    if period == 0:
        return value
    return value % period


def format_time(seconds: float) -> str:
    if seconds < 0 or seconds != seconds or seconds == float("inf"):
        seconds = 0.0
    total = int(seconds)
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"
