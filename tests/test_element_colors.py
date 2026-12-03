"""Scene color resolution tests with mocked GL, textures, and text resources."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np

from avee.gfx.elements.cover import CoverElement
from avee.gfx.elements.text import TextElement


ACCENT = (0.1, 0.7, 0.9, 1.0)


class FakeShader:
    def __init__(self) -> None:
        self.values = {}

    def use(self):
        return self

    def set(self, name, value) -> None:
        self.values[name] = value

    def set_texture(self, name, unit) -> None:
        self.values[name] = unit


class FakeTexture:
    def bind(self, unit) -> None:
        pass


def test_cover_accent_border_skips_hex_parse(monkeypatch):
    monkeypatch.setattr("avee.gfx.elements.cover.gl.glBindVertexArray", lambda value: None)
    monkeypatch.setattr("avee.gfx.elements.cover.gl.glDrawArrays", lambda *args: None)
    element = CoverElement.__new__(CoverElement)
    element.enabled = True
    element.config = {"border_color": "accent", "shape": "circle"}
    element.palette = [ACCENT]
    element.texture = FakeTexture()
    element.shader = FakeShader()
    element.vao = 1
    state = SimpleNamespace(
        viewport=(800, 600),
        shake=np.zeros(2, dtype=np.float32),
        pulse=0.0,
        time=0.0,
    )
    renderer = SimpleNamespace(projection=np.eye(4, dtype=np.float32))
    element.render(renderer, state)
    assert element.shader.values["u_border_color"] == ACCENT


class FakeTextCache:
    def __init__(self) -> None:
        self.color = None

    def get(self, text, size, color, font):
        self.color = color
        return SimpleNamespace(texture=FakeTexture(), width=100, height=20)


class FakeSprite:
    def draw(self, *args, **kwargs):
        pass


def test_text_accent_skips_hex_parse_and_applies_opacity():
    element = TextElement({"type": "text", "text": "{artist}", "color": "accent", "opacity": 0.5})
    textcache = FakeTextCache()
    renderer = SimpleNamespace(
        textcache=textcache,
        sprite=FakeSprite(),
        projection=np.eye(4, dtype=np.float32),
    )
    state = SimpleNamespace(
        title="Title",
        artist="Artist",
        position=0,
        duration=100,
        viewport=(800, 600),
        palette=[ACCENT],
    )
    element.render(renderer, state)
    assert textcache.color == ACCENT[:3] + (0.5,)
