"""Base scene element."""

from __future__ import annotations

from avee.gfx.paths import normalized_to_px


class Element:
    def __init__(self, config: dict) -> None:
        self.config = config
        self.enabled = bool(config.get("visible", True))
        self.blend = config.get("blend", "alpha")

    def position_px(self, state):
        return normalized_to_px(self.config.get("position", [0.5, 0.5]), *state.viewport)

    def update(self, state) -> None:
        pass

    def render(self, renderer, state) -> None:
        pass

    def on_track(self, track, palette: list) -> None:
        pass

    def dispose(self) -> None:
        pass
