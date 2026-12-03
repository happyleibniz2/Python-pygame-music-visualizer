"""Camera-motion feedback trails."""

from __future__ import annotations

from avee.gfx.effects.base import Effect
from avee.gfx.gl import RenderTarget, ShaderProgram, set_blend


class MotionBlurEffect(Effect):
    def __init__(self, config: dict) -> None:
        super().__init__(config)
        self.shader = ShaderProgram("fullscreen.vert", "motion_blur.frag")
        self.history: RenderTarget | None = None
        self._reset = True

    def resize(self, width: int, height: int) -> None:
        if self.history is not None:
            self.history.dispose()
        self.history = RenderTarget(width, height)
        self._reset = True

    def reset(self) -> None:
        self._reset = True

    def apply(self, renderer, source, dest, state):
        if self.history is None:
            self.resize(source.width, source.height)
        if self._reset:
            renderer.copy(source, self.history)
            renderer.copy(source, dest)
            self._reset = False
            return dest
        decay = min(0.97, max(0.0, float(self.config.get("decay", 0.82))))
        influence = float(self.config.get("shake_influence", 0.3))
        offset = (
            -float(state.shake[0]) / max(1, source.width) * influence,
            -float(state.shake[1]) / max(1, source.height) * influence,
        )
        zoom = 1.0 + float(self.config.get("zoom", 0.0015)) * state.frame.beat_strength
        set_blend("none")
        dest.bind()
        self.shader.use()
        self.shader.set("u_decay", decay)
        self.shader.set("u_offset", offset)
        self.shader.set("u_zoom", zoom)
        self.shader.set_texture("u_texture", 0)
        self.shader.set_texture("u_history", 1)
        source.texture.bind(0)
        self.history.texture.bind(1)
        renderer.quad.draw()
        renderer.copy(dest, self.history)
        return dest

    def dispose(self) -> None:
        self.shader.dispose()
        if self.history is not None:
            self.history.dispose()
            self.history = None
