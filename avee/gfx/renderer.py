"""Scene FBO, post-processing chain, and final composite."""

from __future__ import annotations

from OpenGL import GL as gl

from avee.gfx.effects import create_effect
from avee.gfx.gl import FullscreenQuad, RenderTarget, ShaderProgram, ortho_matrix, set_blend
from avee.gfx.sprite import SpriteRenderer
from avee.gfx.textcache import TextCache


class Renderer:
    def __init__(self, width: int, height: int, render_scale: float = 1.0) -> None:
        self.render_scale = float(render_scale)
        self.quad = FullscreenQuad()
        self.sprite = SpriteRenderer()
        self.textcache = TextCache()
        self.composite_shader = ShaderProgram("fullscreen.vert", "composite.frag")
        self.copy_shader = ShaderProgram("fullscreen.vert", "copy.frag")
        self.effects = []
        self.scene_target: RenderTarget | None = None
        self.ping: RenderTarget | None = None
        self.pong: RenderTarget | None = None
        self.window_size = (width, height)
        self.render_size = (width, height)
        self.projection = ortho_matrix(0, width, 0, height)
        self.fade = 1.0
        self.resize(width, height)

    def resize(self, width: int, height: int) -> None:
        width = max(1, int(width))
        height = max(1, int(height))
        self.window_size = (width, height)
        render_width = max(1, int(width * self.render_scale))
        render_height = max(1, int(height * self.render_scale))
        self.render_size = (render_width, render_height)
        for target in (self.scene_target, self.ping, self.pong):
            if target is not None:
                target.dispose()
        self.scene_target = RenderTarget(render_width, render_height)
        self.ping = RenderTarget(render_width, render_height)
        self.pong = RenderTarget(render_width, render_height)
        self.projection = ortho_matrix(0, render_width, 0, render_height)
        for effect in self.effects:
            effect.resize(render_width, render_height)
            effect.reset()

    def set_effects(self, configs: list[dict]) -> None:
        for effect in self.effects:
            effect.dispose()
        self.effects = [create_effect(config) for config in configs]
        for effect in self.effects:
            effect.resize(*self.render_size)

    def get_effect(self, name: str):
        return next((effect for effect in self.effects if effect.name == name), None)

    def reset_effect_history(self) -> None:
        for effect in self.effects:
            effect.reset()

    def copy(self, source: RenderTarget, dest: RenderTarget) -> None:
        set_blend("none")
        dest.bind()
        self.copy_shader.use()
        self.copy_shader.set_texture("u_texture", 0)
        source.texture.bind(0)
        self.quad.draw()

    def render(self, scene, state) -> None:
        state.viewport = self.render_size
        self.scene_target.bind(clear=(0, 0, 0, 1))
        scene.render(self, state)

        current = self.scene_target
        destinations = (self.ping, self.pong)
        index = 0
        for effect in self.effects:
            if not effect.enabled:
                continue
            dest = destinations[index % 2]
            index += 1
            current = effect.apply(self, current, dest, state)

        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)
        gl.glViewport(0, 0, *self.window_size)
        set_blend("none")
        self.composite_shader.use()
        self.composite_shader.set("u_fade", float(self.fade))
        self.composite_shader.set_texture("u_texture", 0)
        current.texture.bind(0)
        self.quad.draw()
        set_blend("alpha")

    def dispose(self) -> None:
        for effect in self.effects:
            effect.dispose()
        self.effects.clear()
        for target in (self.scene_target, self.ping, self.pong):
            if target is not None:
                target.dispose()
        self.scene_target = self.ping = self.pong = None
        self.textcache.dispose()
        self.sprite.dispose()
        self.composite_shader.dispose()
        self.copy_shader.dispose()
        self.quad.dispose()
