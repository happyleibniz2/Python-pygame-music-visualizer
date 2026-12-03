"""Dynamic track text element."""

from __future__ import annotations

from avee.gfx.elements.base import Element
from avee.util.colors import hex_to_rgba, with_alpha
from avee.util.mathx import format_time


class TextElement(Element):
    def _text(self, state) -> str:
        template = str(self.config.get("text", "{title}"))
        replacements = {
            "{title}": state.title,
            "{artist}": state.artist,
            "{time}": format_time(state.position),
            "{duration}": format_time(state.duration),
            "{position}": f"{format_time(state.position)} / {format_time(state.duration)}",
        }
        for key, value in replacements.items():
            template = template.replace(key, value)
        return template

    def render(self, renderer, state) -> None:
        if not self.enabled:
            return
        text = self._text(state)
        if not text:
            return
        cfg = self.config
        size = max(8, int(float(cfg.get("size", 0.03)) * state.viewport[1]))
        color_value = cfg.get("color", "#FFFFFF")
        opacity = float(cfg.get("opacity", 1.0))
        if color_value == "accent" and state.palette:
            color = with_alpha(state.palette[0], opacity)
        else:
            color = hex_to_rgba("#FFFFFF" if color_value == "accent" else color_value, opacity)
        entry = renderer.textcache.get(text, size, color, cfg.get("font", "body"))
        if entry is None:
            return
        x, y = self.position_px(state)
        align = cfg.get("align", "left")
        if align == "center":
            x -= entry.width * 0.5
        elif align == "right":
            x -= entry.width
        valign = cfg.get("valign", "center")
        if valign == "center":
            y -= entry.height * 0.5
        elif valign == "top":
            y -= entry.height
        if cfg.get("shadow", True):
            renderer.sprite.draw(entry.texture, renderer.projection, x + 2, y - 2, entry.width, entry.height, (0, 0, 0, color[3] * 0.55))
        renderer.sprite.draw(entry.texture, renderer.projection, x, y, entry.width, entry.height, (1, 1, 1, 1))
