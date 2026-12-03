"""Pure touch-input and settings-scroll logic. No display or audio is created."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from avee.app import AveeApp
from avee.ui.overlay import PlayerOverlay
from avee.ui.widgets import UIInput


class FakeMouse:
    def __init__(self, pos=(500, 500), pressed=True) -> None:
        self.pos = pos
        self.pressed = pressed

    def get_pos(self):
        return self.pos

    def get_pressed(self, _count):
        return (self.pressed, False, False)


class FakePygame:
    QUIT = 1
    KEYDOWN = 2
    VIDEORESIZE = 3
    FINGERDOWN = 4
    FINGERMOTION = 5
    FINGERUP = 6
    MOUSEMOTION = 7
    MOUSEBUTTONDOWN = 8
    MOUSEBUTTONUP = 9
    MOUSEWHEEL = 10
    DROPFILE = 11

    def __init__(self, events) -> None:
        self._events = list(events)
        self.event = SimpleNamespace(get=lambda: list(self._events))
        self.mouse = FakeMouse()


class FakeOverlay:
    def __init__(self, contains=True) -> None:
        self.contains = contains
        self.scrolls: list[float] = []

    def settings_content_contains(self, _x, _y):
        return self.contains

    def scroll_settings(self, amount):
        self.scrolls.append(amount)


def make_app(events, contains=True, active_key=None):
    app = AveeApp.__new__(AveeApp)
    app.pygame = FakePygame(events)
    app.window_size = (800, 600)
    app.show_settings = True
    app.overlay = FakeOverlay(contains)
    app.ui = SimpleNamespace(active_key=active_key)
    app.last_mouse_activity = 0.0
    app._touch_active = False
    app._touch_id = None
    app._touch_pos = (0.0, 0.0)
    app._touch_last = (0.0, 0.0)
    app._touch_scroll_candidate = False
    app._touch_scroll_armed = False
    return app


def finger(kind, finger_id=1, x=0.25, y=0.5):
    return SimpleNamespace(type=kind, finger_id=finger_id, x=x, y=y)


def test_finger_down_maps_normalized_position_and_overrides_mouse():
    app = make_app([finger(FakePygame.FINGERDOWN, x=0.25, y=0.5)])
    data = UIInput()

    app._events(data)

    assert data.pressed and data.down
    assert (data.x, data.y) == (200.0, 300.0)
    assert app._touch_active
    assert app._touch_scroll_candidate


def test_scroll_arms_only_when_no_widget_captured_touch():
    app = make_app([finger(FakePygame.FINGERDOWN)], active_key=None)
    app._events(UIInput())
    app._update_touch_scroll()
    assert app._touch_scroll_armed

    app = make_app([finger(FakePygame.FINGERDOWN)], active_key="volume")
    app._events(UIInput())
    app._update_touch_scroll()
    assert not app._touch_scroll_armed


def test_touch_outside_settings_content_never_scrolls():
    app = make_app([finger(FakePygame.FINGERDOWN)], contains=False)
    app._events(UIInput())
    app._update_touch_scroll()

    app.pygame._events = [finger(FakePygame.FINGERMOTION, y=0.3)]
    data = UIInput()
    app._events(data)

    assert not app._touch_scroll_armed
    assert app.overlay.scrolls == []
    assert (data.x, data.y) == (200.0, 180.0)


def test_armed_touch_drag_scrolls_with_natural_direction():
    app = make_app([finger(FakePygame.FINGERDOWN, y=0.5)])
    app._events(UIInput())
    app._update_touch_scroll()

    app.pygame._events = [finger(FakePygame.FINGERMOTION, y=0.4)]
    data = UIInput()
    app._events(data)

    assert app.overlay.scrolls == [60.0]
    assert data.down and not data.pressed


def test_finger_up_releases_and_disarms_scroll():
    app = make_app([finger(FakePygame.FINGERDOWN)])
    app._events(UIInput())
    app._update_touch_scroll()

    app.pygame._events = [finger(FakePygame.FINGERUP)]
    data = UIInput()
    app._events(data)

    assert data.released and not data.down
    assert not app._touch_active
    assert not app._touch_scroll_armed


def test_no_touch_events_use_mouse_position():
    app = make_app([])
    app.pygame.mouse.pos = (123, 456)
    data = UIInput()

    app._events(data)

    assert (data.x, data.y) == (123.0, 456.0)
    assert data.down


def test_settings_scroll_clamps_to_available_range():
    overlay = PlayerOverlay(object(), object())
    overlay.settings_max_scroll = 100.0

    overlay.scroll_settings(60.0)
    assert overlay.settings_scroll == 60.0

    overlay.scroll_settings(80.0)
    assert overlay.settings_scroll == 100.0

    overlay.scroll_settings(-500.0)
    assert overlay.settings_scroll == 0.0


def test_settings_content_hit_test_requires_rendered_rect():
    overlay = PlayerOverlay(object(), object())
    assert not overlay.settings_content_contains(10, 10)

    overlay.settings_content_rect = (0.0, 0.0, 100.0, 50.0)
    assert overlay.settings_content_contains(10, 10)
    assert not overlay.settings_content_contains(101, 10)


def test_settings_viewport_keeps_content_above_transport_when_shrunk():
    overlay = PlayerOverlay(object(), object())

    rect, max_scroll, content_height = overlay.settings_viewport(700, 300)

    assert rect[3] > 0
    assert rect[1] + rect[3] <= 300 - 116
    assert max_scroll == pytest.approx(content_height - rect[3])


def test_settings_viewport_needs_no_scroll_in_tall_window():
    overlay = PlayerOverlay(object(), object())

    _rect, max_scroll, _content_height = overlay.settings_viewport(1280, 760)

    assert max_scroll == 0.0


def test_settings_viewport_uses_effect_tab_height():
    overlay = PlayerOverlay(object(), object())
    overlay.settings_tab = "effects"

    rect, max_scroll, content_height = overlay.settings_viewport(1280, 540)

    assert content_height == 374.0
    assert max_scroll == pytest.approx(374.0 - rect[3])
