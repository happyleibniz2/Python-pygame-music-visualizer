"""Mirrored frame compositing."""

from __future__ import annotations

from avee.gfx.effects.base import Effect
from avee.gfx.gl import ShaderProgram, set_blend


class MirrorEffect(Effect):
    def __init__(self, config: dict) -> None:
        super().__init__(config)
        self.shader = ShaderProgram("fullscreen.vert", "mirror.frag")

    def apply(self, renderer, source, dest, state):
        set_blend("none")
        dest.bind()
        self.shader.use()
        axis = 1.0 if str(self.config.get("axis", "x")).lower() in {"y", "vertical"} else 0.0
        self.shader.set("u_axis", axis)
        self.shader.set("u_mix", float(self.config.get("mix", 0.5)))
        self.shader.set_texture("u_texture", 0)
        source.texture.bind(0)
        renderer.quad.draw()
        return dest

    def dispose(self) -> None:
        self.shader.dispose()
