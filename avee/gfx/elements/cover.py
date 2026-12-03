"""Album-art element with generated fallback artwork."""

from __future__ import annotations

import math

import numpy as np
from OpenGL import GL as gl

from avee.gfx.elements.base import Element
from avee.gfx.gl import ShaderProgram, Texture2D, offset
from avee.gfx.palette import default_palette
from avee.util.colors import hex_to_rgba


def generate_cover_surface(title: str, artist: str, palette: list, size: int = 512):
    """Create attractive deterministic album art when no embedded cover exists."""
    import pygame

    palette = palette or default_palette(f"{title}{artist}")
    top = np.asarray(palette[min(1, len(palette) - 1)][:3], dtype=np.float32)
    bottom = np.asarray(palette[0][:3], dtype=np.float32) * 0.22
    ys = np.linspace(0.0, 1.0, size, dtype=np.float32)[:, None, None]
    gradient = bottom[None, None, :] * (1.0 - ys) + top[None, None, :] * ys
    gradient = np.repeat(gradient, size, axis=1)
    xx, yy = np.meshgrid(np.linspace(-1, 1, size), np.linspace(-1, 1, size))
    glow = np.exp(-((xx + 0.25) ** 2 + (yy - 0.2) ** 2) * 2.2)[..., None]
    accent = np.asarray(palette[0][:3], dtype=np.float32)
    gradient = np.clip(gradient + glow * accent * 0.45, 0.0, 1.0)
    pixels = (gradient * 255).astype(np.uint8)
    surface = pygame.image.frombuffer(np.ascontiguousarray(pixels).tobytes(), (size, size), "RGB").copy()

    pygame.draw.circle(surface, (255, 255, 255), (size // 2, size // 2), int(size * 0.32), max(2, size // 128))
    initial = next((ch for ch in (title or "A").upper() if ch.isalnum()), "A")
    if not pygame.font.get_init():
        pygame.font.init()
    font = pygame.font.Font(None, int(size * 0.55))
    text = font.render(initial, True, (245, 250, 255))
    text.set_alpha(230)
    surface.blit(text, text.get_rect(center=(size // 2, size // 2)))
    return surface


class CoverElement(Element):
    def __init__(self, config: dict) -> None:
        super().__init__(config)
        self.shader = ShaderProgram("image.vert", "image.frag")
        vertices = np.array(
            [
                -1.0, -1.0, 0.0, 0.0,
                1.0, -1.0, 1.0, 0.0,
                -1.0, 1.0, 0.0, 1.0,
                1.0, 1.0, 1.0, 1.0,
            ],
            dtype=np.float32,
        )
        self.vao = gl.glGenVertexArrays(1)
        self.vbo = gl.glGenBuffers(1)
        gl.glBindVertexArray(self.vao)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self.vbo)
        gl.glBufferData(gl.GL_ARRAY_BUFFER, vertices.nbytes, vertices, gl.GL_STATIC_DRAW)
        gl.glEnableVertexAttribArray(0)
        gl.glVertexAttribPointer(0, 2, gl.GL_FLOAT, gl.GL_FALSE, 16, offset(0))
        gl.glEnableVertexAttribArray(1)
        gl.glVertexAttribPointer(1, 2, gl.GL_FLOAT, gl.GL_FALSE, 16, offset(8))
        gl.glBindVertexArray(0)
        self.texture: Texture2D | None = None
        self.palette = []
        self.set_artwork(None, "Avee Py", "OpenGL", [])

    def set_artwork(self, surface, title: str, artist: str, palette: list) -> None:
        if surface is None:
            surface = generate_cover_surface(title, artist, palette or default_palette(f"{title}{artist}"))
        if self.texture is not None:
            self.texture.dispose()
        self.texture = Texture2D.from_surface(surface, mipmaps=True)
        self.palette = palette or []

    def on_track(self, track, palette: list) -> None:
        surface = track.cover_surface if track is not None else None
        title = track.title if track is not None else "Avee Py"
        artist = track.artist if track is not None else "OpenGL"
        self.set_artwork(surface, title, artist, palette)

    def render(self, renderer, state) -> None:
        if not self.enabled or self.texture is None:
            return
        cfg = self.config
        center = self.position_px(state) + state.shake
        min_dim = float(min(state.viewport))
        radius = float(cfg.get("radius", 0.145)) * min_dim
        radius *= 1.0 + float(cfg.get("beat_scale", 0.06)) * state.pulse
        rotation = math.radians(float(cfg.get("rotation", 0.0)) + float(cfg.get("spin", 0.0)) * state.time)
        shape_name = cfg.get("shape", "circle")
        shape = {"rect": 0.0, "rounded": 0.0, "circle": 1.0, "polygon": 2.0}.get(shape_name, 1.0)
        border_value = cfg.get("border_color", "#9EF7FF")
        if border_value == "accent" and self.palette:
            border_color = self.palette[0]
        else:
            border_color = hex_to_rgba("#9EF7FF" if border_value == "accent" else border_value)
        self.shader.use()
        self.shader.set("u_projection", renderer.projection)
        self.shader.set("u_center", (float(center[0]), float(center[1])))
        self.shader.set("u_radius", radius)
        self.shader.set("u_rotation", rotation)
        self.shader.set("u_tint", hex_to_rgba(cfg.get("tint", "#FFFFFF")))
        self.shader.set("u_shape", shape)
        self.shader.set("u_corner", float(cfg.get("corner", 0.15)))
        self.shader.set("u_sides", float(cfg.get("sides", 6)))
        self.shader.set("u_border", float(cfg.get("border", 0.02)))
        self.shader.set("u_border_color", border_color)
        self.shader.set("u_opacity", float(cfg.get("opacity", 1.0)))
        self.shader.set_texture("u_texture", 0)
        self.texture.bind(0)
        gl.glBindVertexArray(self.vao)
        gl.glDrawArrays(gl.GL_TRIANGLE_STRIP, 0, 4)
        gl.glBindVertexArray(0)

    def dispose(self) -> None:
        self.shader.dispose()
        if self.texture is not None:
            self.texture.dispose()
            self.texture = None
        gl.glDeleteBuffers(1, [self.vbo])
        gl.glDeleteVertexArrays(1, [self.vao])
        self.vbo = self.vao = 0
