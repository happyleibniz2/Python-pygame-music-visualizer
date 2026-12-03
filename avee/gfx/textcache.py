"""Cached pygame-freetype text textures for OpenGL rendering."""

from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path

from avee.config import FONT_FILES
from avee.gfx.gl import Texture2D
from avee.util.logging import get_logger

log = get_logger("text")


@dataclass(slots=True)
class TextTexture:
    texture: Texture2D
    width: int
    height: int


class TextCache:
    def __init__(self, max_entries: int = 256) -> None:
        self.max_entries = max_entries
        self._fonts: dict[tuple[str, int], object] = {}
        self._entries: OrderedDict[tuple, TextTexture] = OrderedDict()

    @staticmethod
    def _freetype():
        import pygame.freetype

        if not pygame.freetype.get_init():
            pygame.freetype.init()
        return pygame.freetype

    def _font(self, font_key: str, size: int):
        key = (font_key, size)
        if key in self._fonts:
            return self._fonts[key]
        ft = self._freetype()
        path: Path = FONT_FILES.get(font_key, FONT_FILES["body"])
        try:
            if path.is_file():
                font = ft.Font(str(path), size)
            else:
                font = ft.SysFont("segoeui", size)
        except (OSError, RuntimeError):
            log.debug("Falling back to default font for %s", font_key)
            font = ft.Font(None, size)
        self._fonts[key] = font
        return font

    def measure(self, text: str, size: int, font_key: str = "body") -> tuple[int, int]:
        if not text:
            return (0, 0)
        font = self._font(font_key, max(6, int(size)))
        rect = font.get_rect(text)
        return (int(rect.width), int(rect.height))

    def get(self, text: str, size: int, color=(1, 1, 1, 1), font_key: str = "body") -> TextTexture | None:
        if not text:
            return None
        size = max(6, int(size))
        rgba255 = tuple(max(0, min(255, int(round(c * 255)))) for c in color[:4])
        key = (text, size, rgba255, font_key)
        entry = self._entries.get(key)
        if entry is not None:
            self._entries.move_to_end(key)
            return entry
        font = self._font(font_key, size)
        try:
            surface, _rect = font.render(text, fgcolor=rgba255)
        except (ValueError, RuntimeError) as exc:
            log.debug("Text render failed: %s", exc)
            return None
        if surface.get_width() <= 0 or surface.get_height() <= 0:
            return None
        texture = Texture2D.from_surface(surface, mipmaps=False)
        entry = TextTexture(texture=texture, width=surface.get_width(), height=surface.get_height())
        self._entries[key] = entry
        while len(self._entries) > self.max_entries:
            _old_key, old = self._entries.popitem(last=False)
            old.texture.dispose()
        return entry

    def dispose(self) -> None:
        for entry in self._entries.values():
            entry.texture.dispose()
        self._entries.clear()
        self._fonts.clear()
