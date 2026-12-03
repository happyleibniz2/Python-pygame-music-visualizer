"""GPU-instanced bars and line segment renderers."""

from __future__ import annotations

import numpy as np
from OpenGL import GL as gl

from avee.gfx.elements.base import Element
from avee.gfx.gl import ShaderProgram, offset
from avee.gfx.paths import sample_path
from avee.util.colors import hex_to_rgba, hsv_to_rgb, lerp_color

INSTANCE_FLOATS = 12
INSTANCE_STRIDE = INSTANCE_FLOATS * 4


class BarsElement(Element):
    def __init__(self, config: dict) -> None:
        super().__init__(config)
        self.blend = config.get("blend", "add")
        self.shader = ShaderProgram("bars.vert", "bars.frag")
        self.flat_shader = ShaderProgram("flat.vert", "flat.frag")
        self.max_instances = 1024
        self._init_bar_mesh()
        self._init_line_mesh()

    def _init_bar_mesh(self) -> None:
        corners = np.array([-0.5, 0.0, 0.5, 0.0, -0.5, 1.0, 0.5, 1.0], dtype=np.float32)
        self.vao = gl.glGenVertexArrays(1)
        self.quad_vbo = gl.glGenBuffers(1)
        self.instance_vbo = gl.glGenBuffers(1)
        gl.glBindVertexArray(self.vao)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self.quad_vbo)
        gl.glBufferData(gl.GL_ARRAY_BUFFER, corners.nbytes, corners, gl.GL_STATIC_DRAW)
        gl.glEnableVertexAttribArray(0)
        gl.glVertexAttribPointer(0, 2, gl.GL_FLOAT, gl.GL_FALSE, 8, offset(0))

        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self.instance_vbo)
        gl.glBufferData(gl.GL_ARRAY_BUFFER, self.max_instances * INSTANCE_STRIDE, None, gl.GL_DYNAMIC_DRAW)
        attributes = [(1, 2, 0), (2, 2, 8), (3, 2, 16), (4, 2, 24), (5, 4, 32)]
        for location, size, byte_offset in attributes:
            gl.glEnableVertexAttribArray(location)
            gl.glVertexAttribPointer(location, size, gl.GL_FLOAT, gl.GL_FALSE, INSTANCE_STRIDE, offset(byte_offset))
            gl.glVertexAttribDivisor(location, 1)
        gl.glBindVertexArray(0)

    def _init_line_mesh(self) -> None:
        self.line_vao = gl.glGenVertexArrays(1)
        self.line_vbo = gl.glGenBuffers(1)
        gl.glBindVertexArray(self.line_vao)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self.line_vbo)
        gl.glBufferData(gl.GL_ARRAY_BUFFER, (self.max_instances + 1) * 2 * 6 * 4, None, gl.GL_DYNAMIC_DRAW)
        gl.glEnableVertexAttribArray(0)
        gl.glVertexAttribPointer(0, 2, gl.GL_FLOAT, gl.GL_FALSE, 24, offset(0))
        gl.glEnableVertexAttribArray(1)
        gl.glVertexAttribPointer(1, 4, gl.GL_FLOAT, gl.GL_FALSE, 24, offset(8))
        gl.glBindVertexArray(0)

    def _path(self, state):
        path_config = dict(self.config.get("path", {}))
        path_config["position"] = self.config.get("position", [0.5, 0.5])
        return sample_path(
            path_config,
            len(state.frame.bars),
            state.viewport[0],
            state.viewport[1],
            time=state.time,
            title=state.title,
            energy=state.frame.energy,
        )

    @staticmethod
    def _colors(segment: dict, count: int, time: float) -> np.ndarray:
        t = np.linspace(0.0, 1.0, count, dtype=np.float32)
        cycle = float(segment.get("color_cycle", 0.0))
        if cycle:
            colors = [hsv_to_rgb(float(i / max(1, count)) + time * cycle, 0.78, 1.0) for i in range(count)]
            result = np.asarray(colors, dtype=np.float32)
            result[:, 3] *= float(segment.get("opacity", 1.0))
            return result
        start = hex_to_rgba(segment.get("color_from", "#00E5FF"))
        end = hex_to_rgba(segment.get("color_to", "#FF3DF0"))
        offset = float(segment.get("color_blend_offset", 0.0))
        t = np.clip(t + offset, 0.0, 1.0)
        colors = np.asarray([lerp_color(start, end, float(value)) for value in t], dtype=np.float32)
        colors[:, 3] *= float(segment.get("opacity", 1.0))
        return colors

    def render(self, renderer, state) -> None:
        if not self.enabled:
            return
        path = self._path(state)
        positions = path.positions + state.shake
        bars = state.frame.bars
        peaks = state.frame.peaks
        min_dim = float(min(state.viewport))
        for segment in self.config.get("segments", []):
            if segment.get("visible", True) is False:
                continue
            heights = self._heights(segment, bars, min_dim)
            colors = self._colors(segment, len(bars), state.time)
            if segment.get("renderer", "bars") == "line":
                self._render_line(renderer, positions, path, heights, colors, segment, state, min_dim)
            else:
                self._render_bars(renderer, positions, path, heights, colors, segment, state, min_dim)
                if segment.get("peak_dots", False):
                    self._render_peaks(renderer, positions, path, peaks, segment, state, min_dim)

    @staticmethod
    def _heights(segment: dict, bars: np.ndarray, min_dim: float) -> np.ndarray:
        fixed = float(segment.get("fixed_height", 0.0))
        if fixed:
            return np.full(len(bars), fixed * min_dim, dtype=np.float32)
        height = float(segment.get("height", 0.23)) * min_dim
        multiplier = float(segment.get("height_multiplier", 1.0))
        minimum = float(segment.get("min_height", 0.002)) * min_dim
        return np.maximum(minimum, bars * height * multiplier).astype(np.float32)

    def _draw_instances(self, renderer, data: np.ndarray, mirror: bool, shape: float, roundness: float, taper: float) -> None:
        count = len(data)
        if count == 0:
            return
        self.shader.use()
        self.shader.set("u_projection", renderer.projection)
        self.shader.set("u_mirror", 1.0 if mirror else 0.0)
        self.shader.set("u_shape", shape)
        self.shader.set("u_roundness", roundness)
        self.shader.set("u_taper", taper)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self.instance_vbo)
        gl.glBufferData(gl.GL_ARRAY_BUFFER, data.nbytes, data, gl.GL_DYNAMIC_DRAW)
        gl.glBindVertexArray(self.vao)
        gl.glDrawArraysInstanced(gl.GL_TRIANGLE_STRIP, 0, 4, min(count, self.max_instances))
        gl.glBindVertexArray(0)

    def _render_bars(self, renderer, positions, path, heights, colors, segment, state, min_dim) -> None:
        count = min(len(positions), self.max_instances)
        data = np.zeros((count, INSTANCE_FLOATS), dtype=np.float32)
        width = float(segment.get("width", 0.004)) * min_dim
        data[:, 0:2] = positions[:count]
        data[:, 2:4] = path.tangents[:count]
        data[:, 4:6] = path.normals[:count]
        data[:, 6] = width
        data[:, 7] = heights[:count]
        data[:, 8:12] = colors[:count]
        kind = segment.get("renderer", "bars")
        self._draw_instances(
            renderer,
            data,
            bool(segment.get("mirror", False)),
            1.0 if kind == "round" else 0.0,
            float(segment.get("roundness", 1.0)),
            float(segment.get("taper", 0.18)) if kind == "sharp" else 1.0,
        )

    def _render_peaks(self, renderer, positions, path, peaks, segment, state, min_dim) -> None:
        visible = peaks > 0.04
        indices = np.nonzero(visible)[0]
        if len(indices) == 0:
            return
        indices = indices[:self.max_instances]
        max_height = float(segment.get("height", 0.23)) * min_dim * float(segment.get("height_multiplier", 1.0))
        dot = max(2.0, float(segment.get("width", 0.004)) * min_dim * 0.85)
        peak_positions = positions[indices] + path.normals[indices] * (peaks[indices, None] * max_height + dot * 2.0)
        data = np.zeros((len(indices), INSTANCE_FLOATS), dtype=np.float32)
        data[:, 0:2] = peak_positions
        data[:, 2:4] = path.tangents[indices]
        data[:, 4:6] = path.normals[indices]
        data[:, 6:8] = dot
        data[:, 8:12] = (1.0, 1.0, 1.0, 0.75)
        self._draw_instances(renderer, data, True, 1.0, 1.0, 1.0)

    def _render_line(self, renderer, positions, path, heights, colors, segment, state, min_dim) -> None:
        signs = (-1.0, 1.0) if segment.get("mirror", False) else (1.0,)
        closed = self.config.get("path", {}).get("shape", "circle") in {"circle", "polygon", "letter"}
        for sign in signs:
            points = positions + path.normals * (heights * sign)[:, None]
            line_colors = colors
            if closed:
                points = np.vstack([points, points[:1]])
                line_colors = np.vstack([colors, colors[:1]])
            vertices = self._line_vertices(points, line_colors, float(segment.get("width", 0.004)) * min_dim)
            if len(vertices) == 0:
                continue
            self.flat_shader.use()
            self.flat_shader.set("u_projection", renderer.projection)
            gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self.line_vbo)
            gl.glBufferData(gl.GL_ARRAY_BUFFER, vertices.nbytes, vertices, gl.GL_DYNAMIC_DRAW)
            gl.glBindVertexArray(self.line_vao)
            gl.glDrawArrays(gl.GL_TRIANGLE_STRIP, 0, len(vertices))
            gl.glBindVertexArray(0)

    @staticmethod
    def _line_vertices(points: np.ndarray, colors: np.ndarray, width: float) -> np.ndarray:
        count = len(points)
        if count < 2:
            return np.empty((0, 6), dtype=np.float32)
        deltas = np.zeros_like(points)
        deltas[1:-1] = points[2:] - points[:-2]
        deltas[0] = points[1] - points[0]
        deltas[-1] = points[-1] - points[-2]
        lengths = np.linalg.norm(deltas, axis=1, keepdims=True)
        tangents = deltas / np.maximum(lengths, 1e-8)
        normals = np.stack([-tangents[:, 1], tangents[:, 0]], axis=1) * (max(0.5, width) * 0.5)
        vertices = np.zeros((count * 2, 6), dtype=np.float32)
        vertices[0::2, 0:2] = points - normals
        vertices[1::2, 0:2] = points + normals
        vertices[0::2, 2:6] = colors
        vertices[1::2, 2:6] = colors
        return vertices

    def dispose(self) -> None:
        self.shader.dispose()
        self.flat_shader.dispose()
        for buffer in (self.quad_vbo, self.instance_vbo, self.line_vbo):
            gl.glDeleteBuffers(1, [buffer])
        for vao in (self.vao, self.line_vao):
            gl.glDeleteVertexArrays(1, [vao])
        self.quad_vbo = self.instance_vbo = self.line_vbo = 0
        self.vao = self.line_vao = 0
