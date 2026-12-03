"""Multi-scale threshold bloom."""

from __future__ import annotations

from avee.gfx.effects.base import Effect
from avee.gfx.gl import RenderTarget, ShaderProgram, set_blend


class BloomEffect(Effect):
    def __init__(self, config: dict) -> None:
        super().__init__(config)
        self.threshold_shader = ShaderProgram("fullscreen.vert", "bloom_threshold.frag")
        self.blur_shader = ShaderProgram("fullscreen.vert", "blur.frag")
        self.composite_shader = ShaderProgram("fullscreen.vert", "bloom_composite.frag")
        self.levels: list[RenderTarget] = []
        self.temps: list[RenderTarget] = []

    def resize(self, width: int, height: int) -> None:
        self._dispose_targets()
        for divisor in (2, 4, 8):
            w = max(1, width // divisor)
            h = max(1, height // divisor)
            self.levels.append(RenderTarget(w, h))
            self.temps.append(RenderTarget(w, h))

    def _dispose_targets(self) -> None:
        for target in self.levels + self.temps:
            target.dispose()
        self.levels.clear()
        self.temps.clear()

    def apply(self, renderer, source, dest, state):
        if not self.levels:
            self.resize(source.width, source.height)
        set_blend("none")
        radius = float(self.config.get("radius", 1.0))

        self.levels[0].bind()
        self.threshold_shader.use()
        self.threshold_shader.set("u_threshold", float(self.config.get("threshold", 0.55)))
        self.threshold_shader.set("u_knee", 0.25)
        self.threshold_shader.set_texture("u_texture", 0)
        source.texture.bind(0)
        renderer.quad.draw()

        self.blur_shader.use()
        self.blur_shader.set("u_final", 0.0)
        self.blur_shader.set("u_mix", 0.0)
        self.blur_shader.set("u_tint", (1, 1, 1, 1))
        for index, level in enumerate(self.levels):
            if index > 0:
                renderer.copy(self.levels[index - 1], level)
            # renderer.copy() binds its own program; restore the blur program
            # before setting uniforms and drawing the separable blur passes.
            self.blur_shader.use()
            temp = self.temps[index]
            temp.bind()
            self.blur_shader.set("u_direction", (radius / max(1, level.width), 0.0))
            self.blur_shader.set_texture("u_texture", 0)
            level.texture.bind(0)
            renderer.quad.draw()

            level.bind()
            self.blur_shader.set("u_direction", (0.0, radius / max(1, level.height)))
            temp.texture.bind(0)
            renderer.quad.draw()

        dest.bind()
        self.composite_shader.use()
        self.composite_shader.set("u_intensity", float(self.config.get("intensity", 0.5)))
        self.composite_shader.set("u_weights", (0.55, 0.3, 0.15))
        self.composite_shader.set_texture("u_texture", 0)
        self.composite_shader.set_texture("u_bloom0", 1)
        self.composite_shader.set_texture("u_bloom1", 2)
        self.composite_shader.set_texture("u_bloom2", 3)
        source.texture.bind(0)
        for index, level in enumerate(self.levels):
            level.texture.bind(index + 1)
        renderer.quad.draw()
        return dest

    def dispose(self) -> None:
        self.threshold_shader.dispose()
        self.blur_shader.dispose()
        self.composite_shader.dispose()
        self._dispose_targets()
