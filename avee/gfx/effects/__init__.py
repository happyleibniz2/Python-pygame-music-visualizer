"""Screen-space effect registry."""

from __future__ import annotations

from avee.gfx.effects.bloom import BloomEffect
from avee.gfx.effects.blur import BlurEffect
from avee.gfx.effects.color import ColorEffect
from avee.gfx.effects.mirror import MirrorEffect
from avee.gfx.effects.motion_blur import MotionBlurEffect
from avee.gfx.effects.rgb_split import RgbSplitEffect

EFFECT_CLASSES = {
    "bloom": BloomEffect,
    "blur": BlurEffect,
    "color": ColorEffect,
    "mirror": MirrorEffect,
    "motion_blur": MotionBlurEffect,
    "rgb_split": RgbSplitEffect,
}


def create_effect(config: dict):
    kind = config.get("type")
    cls = EFFECT_CLASSES.get(kind)
    if cls is None:
        raise ValueError(f"Unknown effect type: {kind!r}")
    return cls(config)
