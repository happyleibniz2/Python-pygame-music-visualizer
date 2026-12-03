"""Avee-style chromatic channel splitting."""

from __future__ import annotations

import math

from avee.gfx.effects.base import Effect
from avee.gfx.gl import ShaderProgram, set_blend


class RgbSplitEffect(Effect):
    def __init__(self, config: dict) -> None:
        super().__init__(config)
        self.shader = ShaderProgram("fullscreen.vert", "rgb_split.frag")

    def apply(self, renderer, source, dest, state):
        amount = float(self.config.get("amount", 0.0025))
        reactive = float(self.config.get("reactive", 1.0))
        strength = 0.25 + state.frame.beat_strength * reactive * 2.0 + state.frame.energy * 0.4
        angle = math.radians(float(self.config.get("angle", 0.0)))
        direction = (math.cos(angle) * amount * strength, math.sin(angle) * amount * strength)
        set_blend("none")
        dest.bind()
        self.shader.use()
        self.shader.set("u_direction", direction)
        self.shader.set("u_split0", (1, 0, 0, 1))
        self.shader.set("u_split1", (0, 1, 0, 1))
        self.shader.set("u_split2", (0, 0, 1, 1))
        self.shader.set_texture("u_texture", 0)
        source.texture.bind(0)
        renderer.quad.draw()
        return dest

    def dispose(self) -> None:
        self.shader.dispose()
