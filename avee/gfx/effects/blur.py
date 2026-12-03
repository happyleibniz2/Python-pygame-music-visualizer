"""Separable gaussian blur with original-content compositing."""

from __future__ import annotations

from avee.gfx.effects.base import Effect
from avee.gfx.gl import RenderTarget, ShaderProgram, set_blend
from avee.util.colors import hex_to_rgba


class BlurEffect(Effect):
    def __init__(self, config: dict) -> None:
        super().__init__(config)
        self.shader = ShaderProgram("fullscreen.vert", "blur.frag")
        self.temp: RenderTarget | None = None

    def resize(self, width: int, height: int) -> None:
        if self.temp is not None:
            self.temp.dispose()
        self.temp = RenderTarget(width, height)

    def apply(self, renderer, source, dest, state):
        amount = float(self.config.get("amount", 3.0))
        mix = float(self.config.get("mix", 0.25))
        if self.temp is None:
            self.resize(source.width, source.height)
        set_blend("none")
        self.shader.use()
        self.shader.set("u_tint", hex_to_rgba(self.config.get("tint", "#FFFFFF")))
        self.shader.set_texture("u_original", 1)
        source.texture.bind(1)

        self.temp.bind()
        self.shader.set("u_final", 0.0)
        self.shader.set("u_mix", 0.0)
        self.shader.set("u_direction", (amount / max(1, source.width), 0.0))
        self.shader.set_texture("u_texture", 0)
        source.texture.bind(0)
        renderer.quad.draw()

        dest.bind()
        self.shader.set("u_final", 1.0)
        self.shader.set("u_mix", mix)
        self.shader.set("u_direction", (0.0, amount / max(1, self.temp.height)))
        self.temp.texture.bind(0)
        source.texture.bind(1)
        renderer.quad.draw()
        return dest

    def dispose(self) -> None:
        self.shader.dispose()
        if self.temp is not None:
            self.temp.dispose()
            self.temp = None
