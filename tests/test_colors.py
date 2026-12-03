from __future__ import annotations

import pytest

from avee.util.colors import hex_to_rgba, lerp_color, rgba_to_hex
from avee.util.mathx import exp_damp, format_time, smoothstep


def test_hex_colors_and_alpha():
    assert hex_to_rgba("#12ABEF") == pytest.approx((18 / 255, 171 / 255, 239 / 255, 1))
    assert hex_to_rgba("#FFF") == pytest.approx((1, 1, 1, 1))
    assert hex_to_rgba("#00000080")[3] == pytest.approx(128 / 255)
    assert rgba_to_hex(hex_to_rgba("#12ABEF")) == "#12ABEF"
    assert lerp_color((0, 0, 0, 1), (1, 1, 1, 0), 0.5) == pytest.approx((0.5, 0.5, 0.5, 0.5))


def test_math_helpers():
    assert smoothstep(0, 1, 0.5) == 0.5
    assert smoothstep(0, 1, -1) == 0
    assert exp_damp(0, 1, 5, 0) == 0
    assert 0 < exp_damp(0, 1, 5, 0.1) < 1
    assert format_time(65.9) == "1:05"
    assert format_time(3661) == "1:01:01"
