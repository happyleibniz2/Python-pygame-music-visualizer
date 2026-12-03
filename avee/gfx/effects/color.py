"""Color correction and vignette."""

from __future__ import annotations

from avee.gfx.effects.base import Effect
from avee.gfx.gl import ShaderProgram, set_blend
from avee.util.colors import hex_to_rgba


class ColorEffect(Effect):
    def __init__(self, config: dict) -> None:
        super().__init__(config)
        self.shader = ShaderProgram("fullscreen.vert", "color_correct.frag")

    def apply(self, renderer, source, dest, state):
        set_blend("none")
        dest.bind()
        self.shader.use()
        self.shader.set("u_saturation", float(self.config.get("saturation", 1.0)))
        self.shader.set("u_contrast", float(self.config.get("contrast", 1.0)))
        self.shader.set("u_brightness", float(self.config.get("brightness", 1.0)))
        self.shader.set("u_gamma", float(self.config.get("gamma", 1.0)))
        self.shader.set("u_tint", hex_to_rgba(self.config.get("tint", "#FFFFFF")))
        self.shader.set("u_vignette", float(self.config.get("vignette", 0.0)))
        self.shader.set("u_resolution", (float(dest.width), float(dest.height)))
        self.shader.set_texture("u_texture", 0)
        source.texture.bind(0)
        renderer.quad.draw()
        return dest

    def dispose(self) -> None:
        self.shader.dispose()
