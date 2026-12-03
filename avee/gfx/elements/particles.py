"""Numpy particle simulation rendered as instanced soft quads."""

from __future__ import annotations

import math

import numpy as np
from OpenGL import GL as gl

from avee.gfx.elements.base import Element
from avee.gfx.gl import ShaderProgram, offset
from avee.util.colors import hex_to_rgba


class ParticlesElement(Element):
    def __init__(self, config: dict) -> None:
        super().__init__(config)
        self.blend = config.get("blend", "add")
        self.max_count = max(16, min(4096, int(config.get("count", 256))))
        self.active = 0
        self.positions = np.zeros((self.max_count, 2), dtype=np.float32)
        self.velocities = np.zeros((self.max_count, 2), dtype=np.float32)
        self.life = np.zeros(self.max_count, dtype=np.float32)
        self.max_life = np.ones(self.max_count, dtype=np.float32)
        self.sizes = np.zeros(self.max_count, dtype=np.float32)
        self.colors = np.zeros((self.max_count, 4), dtype=np.float32)
        self.palette: list = []
        self.ambient_accumulator = 0.0
        self.shader = ShaderProgram("particle.vert", "particle.frag")
        self._init_mesh()

    def _init_mesh(self) -> None:
        corners = np.array([-0.5, -0.5, 0.5, -0.5, -0.5, 0.5, 0.5, 0.5], dtype=np.float32)
        self.vao = gl.glGenVertexArrays(1)
        self.quad_vbo = gl.glGenBuffers(1)
        self.instance_vbo = gl.glGenBuffers(1)
        gl.glBindVertexArray(self.vao)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self.quad_vbo)
        gl.glBufferData(gl.GL_ARRAY_BUFFER, corners.nbytes, corners, gl.GL_STATIC_DRAW)
        gl.glEnableVertexAttribArray(0)
        gl.glVertexAttribPointer(0, 2, gl.GL_FLOAT, gl.GL_FALSE, 8, offset(0))
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self.instance_vbo)
        gl.glBufferData(gl.GL_ARRAY_BUFFER, self.max_count * 7 * 4, None, gl.GL_DYNAMIC_DRAW)
        for location, size, byte_offset in ((1, 2, 0), (2, 1, 8), (3, 4, 12)):
            gl.glEnableVertexAttribArray(location)
            gl.glVertexAttribPointer(location, size, gl.GL_FLOAT, gl.GL_FALSE, 28, offset(byte_offset))
            gl.glVertexAttribDivisor(location, 1)
        gl.glBindVertexArray(0)

    def on_track(self, track, palette: list) -> None:
        self.palette = palette or []

    def _spawn(self, count: int, state) -> None:
        count = min(int(count), self.max_count - self.active)
        if count <= 0:
            return
        cfg = self.config
        center = self.position_px(state) + state.shake
        min_dim = float(min(state.viewport))
        start = self.active
        end = start + count
        angles = np.random.uniform(0.0, math.tau, count)
        speed_range = cfg.get("speed", [0.12, 0.34])
        if isinstance(speed_range, (int, float)):
            speed_range = [float(speed_range) * 0.5, float(speed_range)]
        speeds = np.random.uniform(float(speed_range[0]), float(speed_range[1]), count) * min_dim
        speeds *= 0.65 + state.frame.beat_strength * 0.7
        self.positions[start:end] = center
        self.velocities[start:end, 0] = np.cos(angles) * speeds
        self.velocities[start:end, 1] = np.sin(angles) * speeds
        life_range = cfg.get("life", [0.7, 2.1])
        lives = np.random.uniform(float(life_range[0]), float(life_range[1]), count)
        self.life[start:end] = lives
        self.max_life[start:end] = lives
        size_range = cfg.get("size", [0.002, 0.006])
        self.sizes[start:end] = np.random.uniform(float(size_range[0]), float(size_range[1]), count) * min_dim
        base = hex_to_rgba(cfg.get("color", "#9EF7FF"), float(cfg.get("opacity", 0.85)))
        if cfg.get("use_palette", True) and self.palette:
            choices = np.random.randint(0, len(self.palette), count)
            palette_array = np.asarray(self.palette, dtype=np.float32)
            self.colors[start:end] = palette_array[choices]
            self.colors[start:end, 3] = base[3]
        else:
            self.colors[start:end] = base
        self.active = end

    def update(self, state) -> None:
        if not self.enabled:
            return
        cfg = self.config
        frame = state.frame
        if frame.beat and frame.beat_strength > 0.12:
            burst = float(cfg.get("burst", 8)) + float(cfg.get("burst_beat", 24)) * frame.beat_strength
            self._spawn(int(burst), state)
        ambient = float(cfg.get("ambient", 0.0))
        if ambient > 0.0:
            self.ambient_accumulator += ambient * state.dt
            spawn_count = min(16, int(self.ambient_accumulator))
            if spawn_count:
                self._spawn(spawn_count, state)
                self.ambient_accumulator -= spawn_count

        if self.active == 0:
            return
        dt = state.dt
        active = self.active
        self.positions[:active] += self.velocities[:active] * dt
        drag = math.exp(-float(cfg.get("drag", 1.4)) * dt)
        self.velocities[:active] *= drag
        self.velocities[:active, 1] -= float(cfg.get("gravity", 0.0)) * dt
        self.life[:active] -= dt
        alive = self.life[:active] > 0.0
        count = int(np.count_nonzero(alive))
        if count != active:
            self.positions[:count] = self.positions[:active][alive]
            self.velocities[:count] = self.velocities[:active][alive]
            self.life[:count] = self.life[:active][alive]
            self.max_life[:count] = self.max_life[:active][alive]
            self.sizes[:count] = self.sizes[:active][alive]
            self.colors[:count] = self.colors[:active][alive]
        self.active = count

    def render(self, renderer, state) -> None:
        if not self.enabled or self.active == 0:
            return
        count = self.active
        data = np.zeros((count, 7), dtype=np.float32)
        data[:, 0:2] = self.positions[:count] + state.shake
        ratio = np.clip(self.life[:count] / np.maximum(self.max_life[:count], 1e-5), 0.0, 1.0)
        data[:, 2] = self.sizes[:count] * (0.35 + 0.65 * np.sqrt(ratio))
        data[:, 3:7] = self.colors[:count]
        data[:, 6] *= ratio
        self.shader.use()
        self.shader.set("u_projection", renderer.projection)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self.instance_vbo)
        gl.glBufferData(gl.GL_ARRAY_BUFFER, data.nbytes, data, gl.GL_DYNAMIC_DRAW)
        gl.glBindVertexArray(self.vao)
        gl.glDrawArraysInstanced(gl.GL_TRIANGLE_STRIP, 0, 4, count)
        gl.glBindVertexArray(0)

    def dispose(self) -> None:
        self.shader.dispose()
        gl.glDeleteBuffers(1, [self.quad_vbo])
        gl.glDeleteBuffers(1, [self.instance_vbo])
        gl.glDeleteVertexArrays(1, [self.vao])
        self.quad_vbo = self.instance_vbo = self.vao = 0
