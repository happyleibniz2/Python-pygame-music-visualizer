"""Builds and renders the visualizer scene from a preset."""

from __future__ import annotations

from avee.gfx.background import Background
from avee.gfx.elements import create_element
from avee.gfx.gl import set_blend
from avee.gfx.palette import default_palette, extract_palette


class Scene:
    def __init__(self, preset: dict, renderer) -> None:
        self.renderer = renderer
        self.preset = preset
        self.track = None
        self.palette = []
        self.background = Background(preset["background"])
        self.elements = [create_element(config) for config in preset["elements"]]
        renderer.set_effects(preset["effects"])

    def set_preset(self, preset: dict, state) -> None:
        for element in self.elements:
            element.dispose()
        self.preset = preset
        self.background.set_config(preset["background"])
        self.elements = [create_element(config) for config in preset["elements"]]
        self.renderer.set_effects(preset["effects"])
        self.on_track(self.track, state)

    def on_track(self, track, state) -> None:
        self.track = track
        title = track.title if track is not None else "Avee Py"
        artist = track.artist if track is not None else "OpenGL Visualizer"
        duration = track.duration if track is not None else 0.0
        cover = track.cover_surface if track is not None else None
        self.palette = extract_palette(cover) if cover is not None else default_palette(f"{title}{artist}")
        state.set_track(title, artist, duration, self.palette)
        self.background.set_palette(self.palette)
        self.background.set_cover_surface(cover)
        for element in self.elements:
            element.on_track(track, self.palette)

    def update(self, state) -> None:
        for element in self.elements:
            if element.enabled:
                element.update(state)

    def render(self, renderer, state) -> None:
        self.background.render(state)
        for element in self.elements:
            if not element.enabled:
                continue
            set_blend(element.blend)
            element.render(renderer, state)

    def set_path_shape(self, shape: str) -> None:
        for element in self.elements:
            if element.config.get("type") == "bars":
                element.config.setdefault("path", {})["shape"] = shape

    def current_path_shape(self) -> str:
        for element in self.elements:
            if element.config.get("type") == "bars":
                return element.config.get("path", {}).get("shape", "circle")
        return "circle"

    def dispose(self) -> None:
        for element in self.elements:
            element.dispose()
        self.elements.clear()
        self.background.dispose()
