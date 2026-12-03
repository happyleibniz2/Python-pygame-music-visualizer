"""Small vector icons drawn with UI primitives (no icon font required)."""

from __future__ import annotations


def draw_icon(ui, name: str, cx: float, cy: float, size: float, color) -> None:
    s = size
    if name == "play":
        ui.polygon([(cx - s * 0.24, cy - s * 0.34), (cx - s * 0.24, cy + s * 0.34), (cx + s * 0.36, cy)], color)
    elif name == "pause":
        ui.rect(cx - s * 0.26, cy - s * 0.30, s * 0.17, s * 0.60, color, radius=1)
        ui.rect(cx + s * 0.09, cy - s * 0.30, s * 0.17, s * 0.60, color, radius=1)
    elif name in {"next", "previous"}:
        sign = 1.0 if name == "next" else -1.0
        ui.polygon(
            [
                (cx - sign * s * 0.28, cy - s * 0.28),
                (cx - sign * s * 0.28, cy + s * 0.28),
                (cx + sign * s * 0.16, cy),
            ],
            color,
        )
        bar_x = cx + sign * s * 0.24
        ui.rect(bar_x - s * 0.04, cy - s * 0.28, s * 0.08, s * 0.56, color, radius=1)
    elif name in {"volume", "mute"}:
        ui.polygon(
            [
                (cx - s * 0.34, cy - s * 0.12),
                (cx - s * 0.12, cy - s * 0.12),
                (cx + s * 0.10, cy - s * 0.32),
                (cx + s * 0.10, cy + s * 0.32),
                (cx - s * 0.12, cy + s * 0.12),
                (cx - s * 0.34, cy + s * 0.12),
            ],
            color,
        )
        if name == "volume":
            ui.line(cx + s * 0.20, cy - s * 0.18, cx + s * 0.30, cy - s * 0.26, color, max(1.0, s * 0.06))
            ui.line(cx + s * 0.20, cy + s * 0.18, cx + s * 0.30, cy + s * 0.26, color, max(1.0, s * 0.06))
        else:
            ui.line(cx + s * 0.20, cy - s * 0.18, cx + s * 0.38, cy + s * 0.18, color, max(1.0, s * 0.06))
            ui.line(cx + s * 0.20, cy + s * 0.18, cx + s * 0.38, cy - s * 0.18, color, max(1.0, s * 0.06))
    elif name == "playlist":
        for row in range(3):
            y = cy - s * 0.26 + row * s * 0.26
            ui.rect(cx - s * 0.34, y - s * 0.035, s * 0.08, s * 0.07, color)
            ui.rect(cx - s * 0.16, y - s * 0.025, s * 0.50, s * 0.05, color)
    elif name == "settings":
        for row, knob in enumerate((0.15, -0.12, 0.24)):
            y = cy - s * 0.25 + row * s * 0.25
            ui.rect(cx - s * 0.32, y - s * 0.025, s * 0.64, s * 0.05, color)
            ui.circle(cx + knob * s, y, s * 0.09, color)
    elif name == "fullscreen":
        length = s * 0.18
        for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
            x = cx + sx * s * 0.30
            y = cy + sy * s * 0.30
            ui.line(x, y, x - sx * length, y, color, max(1.0, s * 0.055))
            ui.line(x, y, x, y - sy * length, color, max(1.0, s * 0.055))
    elif name == "folder":
        ui.rect(cx - s * 0.32, cy - s * 0.22, s * 0.64, s * 0.46, color, radius=2)
        ui.rect(cx - s * 0.32, cy - s * 0.32, s * 0.28, s * 0.14, color, radius=2)
    elif name == "close":
        ui.line(cx - s * 0.22, cy - s * 0.22, cx + s * 0.22, cy + s * 0.22, color, max(1.0, s * 0.07))
        ui.line(cx - s * 0.22, cy + s * 0.22, cx + s * 0.22, cy - s * 0.22, color, max(1.0, s * 0.07))
    elif name == "repeat":
        ui.text("∞", cx, cy, int(s), color, font="body", align="center", valign="center")
    elif name == "shuffle":
        ui.text("⤨", cx, cy, int(s), color, font="body", align="center", valign="center")
