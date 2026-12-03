"""UI colors and metrics."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Theme:
    accent: tuple = (0.0, 0.82, 1.0, 1.0)
    panel: tuple = (0.025, 0.035, 0.065, 0.90)
    panel_border: tuple = (0.25, 0.65, 0.80, 0.32)
    button: tuple = (0.075, 0.10, 0.16, 0.94)
    button_hover: tuple = (0.12, 0.17, 0.25, 0.98)
    button_active: tuple = (0.0, 0.45, 0.58, 0.96)
    text: tuple = (0.93, 0.97, 1.0, 1.0)
    muted: tuple = (0.55, 0.65, 0.75, 1.0)
    disabled: tuple = (0.32, 0.37, 0.44, 0.8)
    shadow: tuple = (0.0, 0.0, 0.0, 0.45)
