"""Immediate-mode OpenGL widgets and drawing primitives.

Layout coordinates are top-left-origin pixels (matching pygame's mouse). The
renderer converts them to the bottom-left GL projection internally.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from OpenGL import GL as gl

from avee.gfx.gl import ShaderProgram, offset, ortho_matrix, set_blend
from avee.gfx.sprite import SpriteRenderer
from avee.ui.theme import Theme
from avee.util.colors import with_alpha
from avee.util.mathx import clamp


@dataclass
class UIInput:
    x: float = -10000.0
    y: float = -10000.0
    pressed: bool = False
    down: bool = False
    released: bool = False
    wheel: float = 0.0


class UIRenderer:
    def __init__(self, sprite: SpriteRenderer, textcache) -> None:
        self.sprite = sprite
        self.textcache = textcache
        self.rect_shader = ShaderProgram("ui_rect.vert", "ui_rect.frag")
        self.flat_shader = ShaderProgram("flat.vert", "flat.frag")
        self.width = 1
        self.height = 1
        self.projection = ortho_matrix(0, 1, 0, 1)
        self._init_meshes()

    def _init_meshes(self) -> None:
        quad = np.array([-1.0, -1.0, 1.0, -1.0, -1.0, 1.0, 1.0, 1.0], dtype=np.float32)
        self.quad_vao = gl.glGenVertexArrays(1)
        self.quad_vbo = gl.glGenBuffers(1)
        gl.glBindVertexArray(self.quad_vao)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self.quad_vbo)
        gl.glBufferData(gl.GL_ARRAY_BUFFER, quad.nbytes, quad, gl.GL_STATIC_DRAW)
        gl.glEnableVertexAttribArray(0)
        gl.glVertexAttribPointer(0, 2, gl.GL_FLOAT, gl.GL_FALSE, 8, offset(0))

        self.flat_vao = gl.glGenVertexArrays(1)
        self.flat_vbo = gl.glGenBuffers(1)
        gl.glBindVertexArray(self.flat_vao)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self.flat_vbo)
        gl.glBufferData(gl.GL_ARRAY_BUFFER, 4096 * 6 * 4, None, gl.GL_DYNAMIC_DRAW)
        gl.glEnableVertexAttribArray(0)
        gl.glVertexAttribPointer(0, 2, gl.GL_FLOAT, gl.GL_FALSE, 24, offset(0))
        gl.glEnableVertexAttribArray(1)
        gl.glVertexAttribPointer(1, 4, gl.GL_FLOAT, gl.GL_FALSE, 24, offset(8))
        gl.glBindVertexArray(0)

    def begin(self, width: int, height: int) -> None:
        self.width = width
        self.height = height
        self.projection = ortho_matrix(0, width, 0, height)
        gl.glViewport(0, 0, width, height)
        gl.glDisable(gl.GL_SCISSOR_TEST)
        set_blend("alpha")

    def _rect_pixels(self, cx, cy, hx, hy, color, radius=0.0, border=0.0, border_color=None) -> None:
        self.rect_shader.use()
        self.rect_shader.set("u_projection", self.projection)
        self.rect_shader.set("u_rect", (cx, cy, hx, hy))
        self.rect_shader.set("u_color", color)
        self.rect_shader.set("u_radius", float(radius))
        self.rect_shader.set("u_border_width", float(border))
        self.rect_shader.set("u_border_color", border_color or (0, 0, 0, 0))
        gl.glBindVertexArray(self.quad_vao)
        gl.glDrawArrays(gl.GL_TRIANGLE_STRIP, 0, 4)
        gl.glBindVertexArray(0)

    def rect(self, x, y, w, h, color, radius=0.0, border=0.0, border_color=None) -> None:
        if w <= 0 or h <= 0 or color[3] <= 0:
            return
        bottom_y = self.height - y - h
        self._rect_pixels(x + w * 0.5, bottom_y + h * 0.5, w * 0.5, h * 0.5, color, radius, border, border_color)

    def circle(self, cx, cy, radius, color) -> None:
        if radius <= 0:
            return
        self._rect_pixels(cx, self.height - cy, radius, radius, color, radius=radius)

    def text(self, text, x, y, size, color, font="body", align="left", valign="top"):
        entry = self.textcache.get(str(text), int(size), color, font)
        if entry is None:
            return (0, 0)
        if align == "center":
            x -= entry.width * 0.5
        elif align == "right":
            x -= entry.width
        if valign == "center":
            y -= entry.height * 0.5
        elif valign == "bottom":
            y -= entry.height
        bottom_y = self.height - y - entry.height
        self.sprite.draw(entry.texture, self.projection, x, bottom_y, entry.width, entry.height)
        return (entry.width, entry.height)

    def measure(self, text, size, font="body") -> tuple[int, int]:
        return self.textcache.measure(str(text), int(size), font)

    def polygon(self, points, color) -> None:
        if len(points) < 3 or color[3] <= 0:
            return
        vertices = np.zeros((len(points), 6), dtype=np.float32)
        for index, (x, y) in enumerate(points):
            vertices[index, 0] = x
            vertices[index, 1] = self.height - y
            vertices[index, 2:6] = color
        self.flat_shader.use()
        self.flat_shader.set("u_projection", self.projection)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self.flat_vbo)
        gl.glBufferData(gl.GL_ARRAY_BUFFER, vertices.nbytes, vertices, gl.GL_DYNAMIC_DRAW)
        gl.glBindVertexArray(self.flat_vao)
        gl.glDrawArrays(gl.GL_TRIANGLE_FAN, 0, len(vertices))
        gl.glBindVertexArray(0)

    def triangle(self, a, b, c, color) -> None:
        self.polygon([a, b, c], color)

    def line(self, x1, y1, x2, y2, color, width=1.0) -> None:
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy)
        if length < 1e-5:
            return
        nx, ny = -dy / length * width * 0.5, dx / length * width * 0.5
        self.polygon([(x1 + nx, y1 + ny), (x1 - nx, y1 - ny), (x2 - nx, y2 - ny), (x2 + nx, y2 + ny)], color)

    def dispose(self) -> None:
        self.rect_shader.dispose()
        self.flat_shader.dispose()
        for buffer in (self.quad_vbo, self.flat_vbo):
            gl.glDeleteBuffers(1, [buffer])
        for vao in (self.quad_vao, self.flat_vao):
            gl.glDeleteVertexArrays(1, [vao])
        self.quad_vbo = self.flat_vbo = self.quad_vao = self.flat_vao = 0


class UIContext:
    def __init__(self, renderer: UIRenderer, theme: Theme) -> None:
        self.r = renderer
        self.theme = theme
        self.input = UIInput()
        self.active_key: str | None = None
        self.clip_rect = None

    def begin(self, data: UIInput) -> None:
        self.input = data
        self.clip_rect = None

    def push_clip(self, rect) -> None:
        """Clip both GL drawing and widget hit-testing to a top-left rect."""
        self.clip_rect = tuple(float(value) for value in rect)
        x, y, w, h = self.clip_rect
        gl.glEnable(gl.GL_SCISSOR_TEST)
        gl.glScissor(int(x), int(self.r.height - y - h), max(0, int(w)), max(0, int(h)))

    def pop_clip(self) -> None:
        self.clip_rect = None
        gl.glDisable(gl.GL_SCISSOR_TEST)

    def finish_frame(self) -> None:
        if self.input.released:
            self.active_key = None

    def hover(self, rect) -> bool:
        x, y, w, h = rect
        inside = x <= self.input.x <= x + w and y <= self.input.y <= y + h
        if self.clip_rect is not None:
            cx, cy, cw, ch = self.clip_rect
            inside = inside and cx <= self.input.x <= cx + cw and cy <= self.input.y <= cy + ch
        return inside

    def panel(self, rect, title: str | None = None) -> None:
        x, y, w, h = rect
        self.r.rect(x + 3, y + 5, w, h, self.theme.shadow, radius=14)
        self.r.rect(x, y, w, h, self.theme.panel, radius=14, border=1, border_color=self.theme.panel_border)
        if title:
            self.r.text(title, x + 16, y + 12, 13, self.theme.muted, font="display")

    def button(self, key, rect, label=None, icon=None, active=False, accent=False, enabled=True) -> bool:
        from avee.ui.icons import draw_icon

        hover = enabled and self.hover(rect)
        if hover and self.input.pressed:
            self.active_key = key
        clicked = bool(hover and self.input.released and self.active_key == key)
        if not enabled:
            background = with_alpha(self.theme.button, 0.5)
            foreground = self.theme.disabled
        elif active or accent:
            background = self.theme.button_active if not accent else with_alpha(self.theme.accent, 0.82)
            foreground = self.theme.text
        elif hover:
            background = self.theme.button_hover
            foreground = self.theme.text
        else:
            background = self.theme.button
            foreground = self.theme.text
        if self.active_key == key and self.input.down and hover:
            background = self.theme.button_active
        x, y, w, h = rect
        self.r.rect(x, y, w, h, background, radius=min(8, h * 0.25), border=1, border_color=with_alpha(self.theme.panel_border, 0.55))
        if icon:
            draw_icon(self.r, icon, x + w * 0.5, y + h * 0.5, min(w, h) * 0.72, foreground)
        elif label is not None:
            self.r.text(label, x + w * 0.5, y + h * 0.5, min(15, max(10, h * 0.38)), foreground, font="body", align="center", valign="center")
        return clicked

    def toggle(self, key, rect, label, value) -> bool:
        return self.button(key, rect, label=label, active=bool(value))

    def slider(self, key, rect, value, minimum=0.0, maximum=1.0, enabled=True):
        value = clamp((value - minimum) / max(1e-9, maximum - minimum))
        changed = False
        x, y, w, h = rect
        # Keep the visual track slim, but give fingers a full-size target.
        hit_pad = max(0.0, (32.0 - h) * 0.5)
        hit_rect = (x - 6.0, y - hit_pad, w + 12.0, h + hit_pad * 2.0)
        hover = enabled and self.hover(hit_rect)
        if hover and self.input.pressed:
            self.active_key = key
        if enabled and self.active_key == key and (self.input.down or self.input.released):
            fraction = clamp((self.input.x - x) / max(1.0, w))
            if abs(fraction - value) > 1e-6:
                value = fraction
                changed = True
        center_y = y + h * 0.5
        track_h = min(5.0, max(3.0, h * 0.32))
        self.r.rect(x, center_y - track_h * 0.5, w, track_h, with_alpha(self.theme.button_hover, 0.85), radius=track_h * 0.5)
        if value > 0.0:
            self.r.rect(x, center_y - track_h * 0.5, w * value, track_h, with_alpha(self.theme.accent, 0.9 if enabled else 0.35), radius=track_h * 0.5)
        knob_x = x + w * value
        self.r.circle(knob_x, center_y, max(4.0, h * 0.42), self.theme.text if enabled else self.theme.disabled)
        return minimum + value * (maximum - minimum), changed

    def label(self, text, x, y, size=13, color=None, font="body", align="left", valign="top"):
        return self.r.text(text, x, y, size, color or self.theme.text, font=font, align=align, valign=valign)
