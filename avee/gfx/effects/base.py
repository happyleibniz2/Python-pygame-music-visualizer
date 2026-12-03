"""Base class for screen-space effects."""

from __future__ import annotations


class Effect:
    def __init__(self, config: dict) -> None:
        self.config = config
        self.name = str(config.get("type", self.__class__.__name__))
        self.enabled = bool(config.get("enabled", True))

    def resize(self, width: int, height: int) -> None:
        pass

    def reset(self) -> None:
        pass

    def apply(self, renderer, source, dest, state):
        raise NotImplementedError

    def dispose(self) -> None:
        pass
