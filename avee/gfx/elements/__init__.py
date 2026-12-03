"""Scene element factory."""

from __future__ import annotations

from avee.gfx.elements.bars import BarsElement
from avee.gfx.elements.cover import CoverElement
from avee.gfx.elements.particles import ParticlesElement
from avee.gfx.elements.text import TextElement

ELEMENT_CLASSES = {
    "bars": BarsElement,
    "cover": CoverElement,
    "text": TextElement,
    "particles": ParticlesElement,
}


def create_element(config: dict):
    kind = config.get("type")
    cls = ELEMENT_CLASSES.get(kind)
    if cls is None:
        raise ValueError(f"Unknown element type: {kind!r}")
    return cls(config)
