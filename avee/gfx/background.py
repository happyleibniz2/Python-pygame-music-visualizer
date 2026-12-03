"""Animated visualizer backdrop."""

from __future__ import annotations

import numpy as np
from OpenGL import GL as gl

from avee.gfx.gl import FullscreenQuad, ShaderProgram, Texture2D, set_blend
from avee.gfx.palette import darker
from avee.util.colors import hex_to_rgba


class Background:
    def __init__(self, config: dict) -> None:
        self.config = dict(config)
        self.shader = ShaderProgram("fullscreen.vert", "background.frag")
        self.quad = FullscreenQuad()
        self.cover_texture: Texture2D | None = None
        self._dummy = Texture2D(1, 1, data=b"\x00\x00\x00\xff")
        self.palette = []

    def set_config(self, config: dict) -> None:
        self.config = dict(config)

    def set_palette(self, palette: list) -> None:
        self.palette = palette or []

    def set_cover_surface(self, surface) -> None:
        if self.cover_texture is not None:
            self.cover_texture.dispose()
            self.cover_texture = None
        if surface is None:
            return
        import pygame

        try:
            small = pygame.transform.smoothscale(surface, (64, 64))
            self.cover_texture = Texture2D.from_surface(small, mipmaps=False)
        except (pygame.error, ValueError):
            self.cover_texture = None

    def render(self, state) -> None:
        cfg = self.config
        color_a = hex_to_rgba(cfg.get("color_a", "#05070F"))
        color_b = hex_to_rgba(cfg.get("color_b", "#0A1A2F"))
        color_c = hex_to_rgba(cfg.get("color_c", "#142A44"))
        if cfg.get("use_palette", True) and self.palette:
            color_b = darker(self.palette[min(1, len(self.palette) - 1)], 0.22)
            color_c = darker(self.palette[0], 0.38)
        mode_name = cfg.get("mode", "cover_blur")
        mode = {"cover_blur": 0.0, "gradient": 1.0, "grid": 2.0}.get(mode_name, 0.0)
        cover = self.cover_texture or self._dummy
        set_blend("none")
        self.shader.use()
        self.shader.set("u_resolution", tuple(float(v) for v in state.viewport))
        self.shader.set("u_time", float(state.time))
        self.shader.set("u_color_a", color_a)
        self.shader.set("u_color_b", color_b)
        self.shader.set("u_color_c", color_c)
        self.shader.set("u_beat", float(state.frame.beat_strength))
        self.shader.set("u_energy", float(state.frame.energy))
        self.shader.set("u_has_cover", 1.0 if self.cover_texture is not None else 0.0)
        self.shader.set("u_cover_alpha", float(cfg.get("cover_alpha", 0.45)) * float(cfg.get("dim", 0.55)) * 1.6)
        self.shader.set("u_vignette", float(cfg.get("vignette", 0.5)))
        self.shader.set("u_mode", mode)
        self.shader.set_texture("u_cover", 0)
        cover.bind(0)
        self.quad.draw()
        set_blend("alpha")

    def dispose(self) -> None:
        self.shader.dispose()
        self.quad.dispose()
        self._dummy.dispose()
        if self.cover_texture is not None:
            self.cover_texture.dispose()
            self.cover_texture = None
