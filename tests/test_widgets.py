"""Pure immediate-mode widget logic with a no-GL recording renderer."""

from __future__ import annotations

import pytest

from avee.ui.theme import Theme
from avee.ui.widgets import UIContext, UIInput


class FakeRenderer:
    def rect(self, *args, **kwargs):
        pass

    def circle(self, *args, **kwargs):
        pass


def test_slider_handles_press_and_release_in_same_frame():
    ui = UIContext(FakeRenderer(), Theme())
    ui.begin(UIInput(x=50, y=6, pressed=True, released=True, down=False))
    value, changed = ui.slider("seek", (0, 0, 100, 12), 0.0)
    assert changed
    assert value == pytest.approx(0.5)
    ui.finish_frame()
    assert ui.active_key is None


def test_slider_does_not_change_without_capture():
    ui = UIContext(FakeRenderer(), Theme())
    ui.begin(UIInput(x=75, y=6, down=True))
    value, changed = ui.slider("volume", (0, 0, 100, 12), 0.25)
    assert not changed
    assert value == pytest.approx(0.25)


def test_slider_has_expanded_touch_target_around_slim_track():
    ui = UIContext(FakeRenderer(), Theme())
    ui.begin(UIInput(x=50, y=-6, pressed=True, down=True))

    value, changed = ui.slider("seek", (0, 0, 100, 12), 0.0)

    assert changed
    assert value == pytest.approx(0.5)
    assert ui.active_key == "seek"


def test_slider_ignores_touches_far_outside_expanded_target():
    ui = UIContext(FakeRenderer(), Theme())
    ui.begin(UIInput(x=50, y=-20, pressed=True, down=True))

    value, changed = ui.slider("seek", (0, 0, 100, 12), 0.0)

    assert not changed
    assert value == pytest.approx(0.0)
    assert ui.active_key is None


def test_slider_grabs_knob_padding_but_not_far_beyond_it():
    ui = UIContext(FakeRenderer(), Theme())
    ui.begin(UIInput(x=104, y=6, pressed=True, down=True))
    ui.slider("seek", (0, 0, 100, 12), 1.0)
    assert ui.active_key == "seek"

    ui.begin(UIInput(x=107, y=6, pressed=True, down=True))
    ui.active_key = None
    ui.slider("seek", (0, 0, 100, 12), 1.0)
    assert ui.active_key is None
