"""Shared textured-quad sprite renderer used by scene text and the UI."""

from __future__ import annotations

import numpy as np
from OpenGL import GL as gl

from avee.gfx.gl import ShaderProgram, offset


class SpriteRenderer:
    def __init__(self) -> None:
        self.shader = ShaderProgram("sprite.vert", "sprite.frag")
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

    def draw(self, texture, projection, x: float, y: float, width: float, height: float, color=(1, 1, 1, 1)) -> None:
        """Draw in bottom-left-origin pixel coordinates."""
        self.shader.use()
        self.shader.set("u_projection", projection)
        self.shader.set("u_rect", (x + width * 0.5, y + height * 0.5, width * 0.5, height * 0.5))
        self.shader.set("u_color", color)
        self.shader.set_texture("u_texture", 0)
        texture.bind(0)
        gl.glBindVertexArray(self.vao)
        gl.glDrawArrays(gl.GL_TRIANGLE_STRIP, 0, 4)
        gl.glBindVertexArray(0)

    def dispose(self) -> None:
        self.shader.dispose()
        gl.glDeleteBuffers(1, [self.vbo])
        gl.glDeleteVertexArrays(1, [self.vao])
        self.vbo = 0
        self.vao = 0
