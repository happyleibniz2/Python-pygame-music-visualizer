"""Thin OpenGL wrappers: shaders, textures, render targets, and quads.

Importing this module is safe without a GL context. Objects must only be
constructed after pygame has created the application's OpenGL window.
"""

from __future__ import annotations

import ctypes
from pathlib import Path

import numpy as np
from OpenGL import GL as gl

from avee.config import SHADER_DIR
from avee.util.logging import get_logger

log = get_logger("gl")


class GLError(RuntimeError):
    pass


def check_gl_error(where: str = "") -> None:
    error = gl.glGetError()
    if error != gl.GL_NO_ERROR:
        raise GLError(f"OpenGL error 0x{error:04X} at {where}")


def ortho_matrix(left: float, right: float, bottom: float, top: float) -> np.ndarray:
    """Row-major 4x4 orthographic matrix (uploaded with transpose=True)."""
    width = max(1e-6, right - left)
    height = max(1e-6, top - bottom)
    return np.array(
        [
            [2.0 / width, 0.0, 0.0, -(right + left) / width],
            [0.0, 2.0 / height, 0.0, -(top + bottom) / height],
            [0.0, 0.0, -1.0, 0.0],
            [0.0, 0.0, 0.0, 1.0],
        ],
        dtype=np.float32,
    )


def _read_shader(path: str | Path) -> str:
    path = Path(path)
    if not path.is_absolute():
        path = SHADER_DIR / path
    return path.read_text(encoding="utf-8")


def _compile(source: str, shader_type: int, name: str) -> int:
    shader = gl.glCreateShader(shader_type)
    gl.glShaderSource(shader, source)
    gl.glCompileShader(shader)
    status = gl.glGetShaderiv(shader, gl.GL_COMPILE_STATUS)
    if not status:
        message = gl.glGetShaderInfoLog(shader).decode("utf-8", "replace")
        gl.glDeleteShader(shader)
        raise GLError(f"Shader compile failed ({name}):\n{message}")
    return shader


class ShaderProgram:
    def __init__(self, vertex: str, fragment: str) -> None:
        self.name = f"{vertex}+{fragment}"
        vertex_source = _read_shader(vertex)
        fragment_source = _read_shader(fragment)
        vs = _compile(vertex_source, gl.GL_VERTEX_SHADER, vertex)
        fs = _compile(fragment_source, gl.GL_FRAGMENT_SHADER, fragment)
        self.program = gl.glCreateProgram()
        gl.glAttachShader(self.program, vs)
        gl.glAttachShader(self.program, fs)
        gl.glLinkProgram(self.program)
        gl.glDeleteShader(vs)
        gl.glDeleteShader(fs)
        if not gl.glGetProgramiv(self.program, gl.GL_LINK_STATUS):
            message = gl.glGetProgramInfoLog(self.program).decode("utf-8", "replace")
            raise GLError(f"Program link failed ({self.name}):\n{message}")
        self._uniforms: dict[str, int] = {}

    def use(self) -> "ShaderProgram":
        gl.glUseProgram(self.program)
        return self

    def location(self, name: str) -> int:
        if name not in self._uniforms:
            self._uniforms[name] = gl.glGetUniformLocation(self.program, name)
        return self._uniforms[name]

    def set(self, name: str, value) -> None:
        location = self.location(name)
        if location < 0:
            return
        if isinstance(value, (bool, int, np.integer)):
            gl.glUniform1i(location, int(value))
        elif isinstance(value, (float, np.floating)):
            gl.glUniform1f(location, float(value))
        elif isinstance(value, np.ndarray) and value.shape == (4, 4):
            gl.glUniformMatrix4fv(location, 1, gl.GL_TRUE, np.asarray(value, dtype=np.float32))
        else:
            values = list(value)
            if len(values) == 2:
                gl.glUniform2f(location, float(values[0]), float(values[1]))
            elif len(values) == 3:
                gl.glUniform3f(location, float(values[0]), float(values[1]), float(values[2]))
            elif len(values) == 4:
                gl.glUniform4f(location, *[float(v) for v in values])
            elif len(values) == 16:
                matrix = np.asarray(values, dtype=np.float32).reshape(4, 4)
                gl.glUniformMatrix4fv(location, 1, gl.GL_TRUE, matrix)
            else:
                raise TypeError(f"Unsupported uniform {name}: {value!r}")

    def set_texture(self, name: str, unit: int) -> None:
        self.set(name, int(unit))

    def dispose(self) -> None:
        if getattr(self, "program", 0):
            gl.glDeleteProgram(self.program)
            self.program = 0


class Texture2D:
    def __init__(
        self,
        width: int,
        height: int,
        data: bytes | None = None,
        internal_format: int = gl.GL_RGBA8,
        pixel_format: int = gl.GL_RGBA,
        pixel_type: int = gl.GL_UNSIGNED_BYTE,
        mipmaps: bool = False,
    ) -> None:
        self.width = max(1, int(width))
        self.height = max(1, int(height))
        self.internal_format = internal_format
        self.pixel_format = pixel_format
        self.pixel_type = pixel_type
        self.mipmaps = mipmaps
        self.texture = gl.glGenTextures(1)
        gl.glBindTexture(gl.GL_TEXTURE_2D, self.texture)
        gl.glPixelStorei(gl.GL_UNPACK_ALIGNMENT, 1)
        gl.glTexImage2D(
            gl.GL_TEXTURE_2D,
            0,
            internal_format,
            self.width,
            self.height,
            0,
            pixel_format,
            pixel_type,
            data,
        )
        gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_S, gl.GL_CLAMP_TO_EDGE)
        gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_T, gl.GL_CLAMP_TO_EDGE)
        gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MAG_FILTER, gl.GL_LINEAR)
        gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MIN_FILTER, gl.GL_LINEAR_MIPMAP_LINEAR if mipmaps else gl.GL_LINEAR)
        if mipmaps:
            gl.glGenerateMipmap(gl.GL_TEXTURE_2D)

    @classmethod
    def from_surface(cls, surface, mipmaps: bool = True) -> "Texture2D":
        import pygame

        data = pygame.image.tobytes(surface, "RGBA", True)
        return cls(surface.get_width(), surface.get_height(), data=data, mipmaps=mipmaps)

    def bind(self, unit: int = 0) -> None:
        gl.glActiveTexture(gl.GL_TEXTURE0 + unit)
        gl.glBindTexture(gl.GL_TEXTURE_2D, self.texture)

    def update(self, data: bytes, width: int | None = None, height: int | None = None) -> None:
        self.width = int(width or self.width)
        self.height = int(height or self.height)
        gl.glBindTexture(gl.GL_TEXTURE_2D, self.texture)
        gl.glPixelStorei(gl.GL_UNPACK_ALIGNMENT, 1)
        gl.glTexImage2D(
            gl.GL_TEXTURE_2D,
            0,
            self.internal_format,
            self.width,
            self.height,
            0,
            self.pixel_format,
            self.pixel_type,
            data,
        )
        if self.mipmaps:
            gl.glGenerateMipmap(gl.GL_TEXTURE_2D)

    def dispose(self) -> None:
        if getattr(self, "texture", 0):
            gl.glDeleteTextures([self.texture])
            self.texture = 0


class RenderTarget:
    def __init__(self, width: int, height: int) -> None:
        self.width = max(1, int(width))
        self.height = max(1, int(height))
        self.texture = Texture2D(self.width, self.height)
        self.framebuffer = gl.glGenFramebuffers(1)
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, self.framebuffer)
        gl.glFramebufferTexture2D(
            gl.GL_FRAMEBUFFER,
            gl.GL_COLOR_ATTACHMENT0,
            gl.GL_TEXTURE_2D,
            self.texture.texture,
            0,
        )
        status = gl.glCheckFramebufferStatus(gl.GL_FRAMEBUFFER)
        if status != gl.GL_FRAMEBUFFER_COMPLETE:
            raise GLError(f"Incomplete framebuffer: 0x{status:04X}")
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)

    def bind(self, clear=None) -> None:
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, self.framebuffer)
        gl.glViewport(0, 0, self.width, self.height)
        if clear is not None:
            gl.glClearColor(float(clear[0]), float(clear[1]), float(clear[2]), float(clear[3] if len(clear) > 3 else 1.0))
            gl.glClear(gl.GL_COLOR_BUFFER_BIT)

    def dispose(self) -> None:
        if getattr(self, "framebuffer", 0):
            gl.glDeleteFramebuffers(1, [self.framebuffer])
            self.framebuffer = 0
        if getattr(self, "texture", None) is not None:
            self.texture.dispose()
            self.texture = None


class FullscreenQuad:
    """Two-attribute-less fullscreen triangle strip in NDC."""

    def __init__(self) -> None:
        vertices = np.array([-1.0, -1.0, 1.0, -1.0, -1.0, 1.0, 1.0, 1.0], dtype=np.float32)
        self.vao = gl.glGenVertexArrays(1)
        self.vbo = gl.glGenBuffers(1)
        gl.glBindVertexArray(self.vao)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self.vbo)
        gl.glBufferData(gl.GL_ARRAY_BUFFER, vertices.nbytes, vertices, gl.GL_STATIC_DRAW)
        gl.glEnableVertexAttribArray(0)
        gl.glVertexAttribPointer(0, 2, gl.GL_FLOAT, gl.GL_FALSE, 8, ctypes.c_void_p(0))
        gl.glBindVertexArray(0)

    def draw(self) -> None:
        gl.glBindVertexArray(self.vao)
        gl.glDrawArrays(gl.GL_TRIANGLE_STRIP, 0, 4)
        gl.glBindVertexArray(0)

    def dispose(self) -> None:
        if getattr(self, "vbo", 0):
            gl.glDeleteBuffers(1, [self.vbo])
            self.vbo = 0
        if getattr(self, "vao", 0):
            gl.glDeleteVertexArrays(1, [self.vao])
            self.vao = 0


def set_blend(mode: str = "alpha") -> None:
    gl.glEnable(gl.GL_BLEND)
    if mode == "add":
        gl.glBlendFunc(gl.GL_SRC_ALPHA, gl.GL_ONE)
    elif mode == "premult":
        gl.glBlendFunc(gl.GL_ONE, gl.GL_ONE_MINUS_SRC_ALPHA)
    elif mode == "screen":
        gl.glBlendFunc(gl.GL_ONE, gl.GL_ONE_MINUS_SRC_COLOR)
    elif mode == "none":
        gl.glDisable(gl.GL_BLEND)
    else:
        gl.glBlendFunc(gl.GL_SRC_ALPHA, gl.GL_ONE_MINUS_SRC_ALPHA)


def offset(pointer: int):
    return ctypes.c_void_p(pointer)
