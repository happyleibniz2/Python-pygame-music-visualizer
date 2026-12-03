"""Complete immediate-mode player overlay.

This module contains layout and interaction logic only. File dialogs are reached
through explicit button/keyboard actions in the running application.
"""

from __future__ import annotations

from pathlib import Path

from avee.ui.widgets import UIContext, UIInput
from avee.util.colors import with_alpha
from avee.util.mathx import format_time


class PlayerOverlay:
    PATHS = (
        ("circle", "Circle"),
        ("line", "Line"),
        ("polygon", "Polygon"),
        ("letter", "Letter"),
        ("vortex", "Vortex"),
    )
    EFFECT_CONTROLS = {
        "color": ("saturation", 0.0, 2.0),
        "blur": ("amount", 0.0, 8.0),
        "motion_blur": ("decay", 0.40, 0.96),
        "rgb_split": ("amount", 0.0, 0.01),
        "bloom": ("intensity", 0.0, 1.5),
        "mirror": ("mix", 0.0, 1.0),
    }
    EFFECT_LABELS = {
        "color": "Color",
        "blur": "Blur",
        "motion_blur": "Motion",
        "rgb_split": "RGB split",
        "bloom": "Bloom",
        "mirror": "Mirror",
    }

    def __init__(self, app, ui: UIContext) -> None:
        self.app = app
        self.ui = ui
        self.settings_tab = "look"
        self.settings_scroll = 0
        self.settings_content_rect = None
        self.settings_max_scroll = 0.0
        self.playlist_scroll = 0
        self.scrubbing = False
        self.scrub_position = 0.0

    def settings_content_contains(self, x: float, y: float) -> bool:
        rect = self.settings_content_rect
        if rect is None:
            return False
        rx, ry, rw, rh = rect
        return rx <= x <= rx + rw and ry <= y <= ry + rh

    def scroll_settings(self, amount: float) -> None:
        self.settings_scroll = max(
            0.0,
            min(self.settings_max_scroll, self.settings_scroll + float(amount)),
        )

    def _ellipsis(self, text: str, size: int, max_width: float, font: str = "body") -> str:
        text = str(text)
        if self.ui.r.measure(text, size, font)[0] <= max_width:
            return text
        if max_width < 20:
            return ""
        result = text
        while result and self.ui.r.measure(result + "…", size, font)[0] > max_width:
            result = result[:-1]
        return (result + "…") if result else "…"

    def render(self, data: UIInput) -> None:
        app = self.app
        width, height = app.window_size
        self.ui.r.begin(width, height)
        self.ui.begin(data)
        if not app.ui_visible or not app.show_settings:
            self.settings_content_rect = None
            self.settings_max_scroll = 0.0
        if app.ui_visible:
            if not app.engine.has_track:
                self._start_screen(width, height)
            if app.show_playlist:
                self._playlist(width, height)
            if app.show_settings:
                self._settings(width, height)
            self._transport(width, height)
        if app.toast_remaining > 0.0 and app.toast_text:
            self._toast(width, height)
        if app.config.show_fps and app.ui_visible:
            self._fps(width)
        self.ui.finish_frame()

    def _start_screen(self, width: int, height: int) -> None:
        app = self.app
        ui = self.ui
        theme = ui.theme
        ui.r.rect(0, 0, width, height, (0.005, 0.01, 0.025, 0.20))
        panel_w = min(580.0, width - 40.0)
        panel_h = min(410.0, max(270.0, height - 170.0))
        x = (width - panel_w) * 0.5
        y = max(18.0, (height - 116.0 - panel_h) * 0.5)
        ui.panel((x, y, panel_w, panel_h))
        ui.label("AVEE  PY", x + panel_w * 0.5, y + 28, 28, theme.text, font="display", align="center")
        ui.label("MUSIC IN MOTION", x + panel_w * 0.5, y + 67, 11, theme.accent, font="display", align="center")
        ui.label(
            "Drop audio anywhere, or choose files to begin.",
            x + panel_w * 0.5,
            y + 99,
            14,
            theme.muted,
            align="center",
        )
        if ui.button("start-open", (x + 28, y + 130, panel_w - 56, 42), label="OPEN MUSIC", icon=None, accent=True):
            app.open_files()
        recent_y = y + 190
        ui.label("RECENT TRACKS", x + 30, recent_y, 11, theme.muted, font="display")
        recent = [path for path in app.config.recent_files if path][:4]
        available_rows = max(0, min(len(recent), int((y + panel_h - recent_y - 16) // 38)))
        if not recent and panel_h >= 320:
            ui.label("Your recently played tracks will appear here.", x + 30, recent_y + 22, 13, theme.muted)
        for row in range(available_rows):
            path = recent[row]
            name = Path(path).stem
            row_y = recent_y + 24 + row * 38
            if ui.button(f"recent-{row}", (x + 26, row_y, panel_w - 52, 32), label=""):
                app.play_recent(path)
            ui.label(self._ellipsis(name, 13, panel_w - 82), x + 40, row_y + 8, 13, theme.text)
        if app.loading:
            ui.label("Loading audio…", x + panel_w - 30, y + 148, 12, theme.accent, align="right")

    def _transport(self, width: int, height: int) -> None:
        app = self.app
        ui = self.ui
        theme = ui.theme
        engine = app.engine
        x, y, w, h = 16.0, height - 116.0, width - 32.0, 100.0
        ui.panel((x, y, w, h))

        duration = engine.duration
        position = self.scrub_position if self.scrubbing else engine.position
        seek_rect = (x + 14, y + 9, w - 28, 12)
        seek_value, changed = ui.slider(
            "transport-seek",
            seek_rect,
            position,
            0.0,
            max(0.001, duration),
            enabled=engine.has_track and not app.loading,
        )
        if changed and engine.has_track:
            self.scrubbing = True
            self.scrub_position = seek_value
        if self.scrubbing and ui.input.released:
            if engine.has_track:
                app.seek(self.scrub_position)
            self.scrubbing = False
        ui.label(format_time(position), x + 16, y + 27, 10, theme.muted, font="mono")
        ui.label(format_time(duration), x + w - 16, y + 27, 10, theme.muted, font="mono", align="right")

        button_y = y + 49
        if ui.button("previous", (x + 14, button_y, 40, 40), icon="previous", enabled=bool(app.playlist.tracks)):
            app.previous_track()
        playing = engine.is_playing
        if ui.button(
            "play-pause",
            (x + 61, button_y - 3, 46, 46),
            icon="pause" if playing else "play",
            accent=True,
            enabled=engine.has_track and not app.loading,
        ):
            app.toggle_pause()
        if ui.button("next", (x + 114, button_y, 40, 40), icon="next", enabled=bool(app.playlist.tracks)):
            app.next_track()

        title_x = x + 170
        right_reserved = 350 if width >= 940 else 154
        title_width = max(80.0, w - 170 - right_reserved)
        title = app.scene_state.title if engine.has_track else "Drop music to begin"
        artist = app.scene_state.artist if engine.has_track else "O: open   •   Space: play   •   H: hide controls"
        if app.loading:
            artist = "Loading " + Path(app.loading_path).name
        ui.label(self._ellipsis(title, 15, title_width), title_x, button_y + 2, 15, theme.text)
        ui.label(self._ellipsis(artist, 11, title_width), title_x, button_y + 25, 11, theme.muted)

        right = x + w - 14
        for key, icon, offset in (
            ("fullscreen", "fullscreen", 40),
            ("settings", "settings", 82),
            ("playlist", "playlist", 124),
        ):
            active = app.show_settings if key == "settings" else app.show_playlist if key == "playlist" else app.fullscreen
            if ui.button(key, (right - offset, button_y + 2, 36, 36), icon=icon, active=active):
                if key == "fullscreen":
                    app.toggle_fullscreen()
                elif key == "settings":
                    app.toggle_settings()
                else:
                    app.toggle_playlist()

        if width >= 940:
            volume_icon = "mute" if app.config.volume <= 0.001 else "volume"
            if ui.button("mute", (right - 316, button_y + 2, 34, 36), icon=volume_icon):
                app.toggle_mute()
            volume, volume_changed = ui.slider(
                "volume",
                (right - 273, button_y + 13, 132, 12),
                app.config.volume,
                0.0,
                1.0,
            )
            if volume_changed:
                app.set_volume(volume)

    def _drawer_rect(self, width: int, height: int) -> tuple[float, float, float, float]:
        drawer_w = min(390.0, width - 28.0)
        return (width - drawer_w - 14.0, 14.0, drawer_w, max(280.0, height - 146.0))

    def _playlist(self, width: int, height: int) -> None:
        app = self.app
        ui = self.ui
        theme = ui.theme
        x, y, w, h = self._drawer_rect(width, height)
        ui.panel((x, y, w, h), "PLAYLIST")
        if ui.button("playlist-close", (x + w - 40, y + 8, 30, 30), icon="close"):
            app.show_playlist = False
        if ui.button("playlist-open", (x + 14, y + 45, (w - 35) * 0.5, 34), label="FILES"):
            app.open_files()
        if ui.button("playlist-folder", (x + 21 + (w - 35) * 0.5, y + 45, (w - 35) * 0.5, 34), label="FOLDER"):
            app.open_folder()
        if ui.button("shuffle", (x + 14, y + 88, (w - 42) * 0.5, 31), label="SHUFFLE", active=app.playlist.shuffle):
            app.playlist.shuffle = not app.playlist.shuffle
        repeat_label = "REPEAT: " + app.playlist.repeat.upper()
        if ui.button("repeat", (x + 21 + (w - 42) * 0.5, y + 88, (w - 42) * 0.5, 31), label=repeat_label, active=app.playlist.repeat != "off"):
            app.cycle_repeat()

        list_y = y + 130
        row_h = 43.0
        count = len(app.playlist.tracks)
        visible_rows = max(1, int((y + h - list_y - 8) // row_h))
        max_scroll = max(0, count - visible_rows)
        if ui.hover((x, list_y, w, y + h - list_y)) and ui.input.wheel:
            self.playlist_scroll -= int(ui.input.wheel * 3)
        self.playlist_scroll = max(0, min(max_scroll, self.playlist_scroll))
        if not count:
            ui.label("No tracks yet", x + w * 0.5, list_y + 28, 16, theme.muted, align="center")
            ui.label("Add files or a music folder.", x + w * 0.5, list_y + 56, 12, theme.muted, align="center")
            return
        start = self.playlist_scroll
        end = min(count, start + visible_rows)
        for index in range(start, end):
            row_y = list_y + (index - start) * row_h
            selected = index == app.playlist.index
            if ui.button(f"track-{index}", (x + 10, row_y, w - 20, row_h - 4), label="", active=selected):
                app.play_index(index)
            number = f"{index + 1:02d}"
            ui.label(number, x + 22, row_y + 12, 10, theme.accent if selected else theme.muted, font="mono")
            name = Path(app.playlist.tracks[index]).stem
            ui.label(self._ellipsis(name, 12, w - 86), x + 54, row_y + 10, 12, theme.text if selected else theme.muted)
        if max_scroll:
            fraction = visible_rows / count
            track_h = y + h - list_y - 8
            indicator_h = max(20.0, track_h * fraction)
            indicator_y = list_y + (track_h - indicator_h) * (start / max_scroll)
            ui.r.rect(x + w - 5, indicator_y, 2, indicator_h, with_alpha(theme.accent, 0.7), radius=1)

    def settings_viewport(
        self, width: int, height: int
    ) -> tuple[tuple[float, float, float, float], float, float]:
        """Visible settings-content rect, scroll range, and full content height.

        The viewport stops above the transport bar so controls remain reachable
        after the user shrinks the window below the normal minimum.
        """
        x, y, w, h = self._drawer_rect(width, height)
        content_height = 374.0 if self.settings_tab == "effects" else 382.0
        content_top = y + 84
        content_bottom = min(y + h - 8.0, height - 124.0)
        content_rect = (x + 2, content_top, w - 4, max(0.0, content_bottom - content_top))
        max_scroll = max(0.0, content_height - content_rect[3])
        return content_rect, max_scroll, content_height

    def _settings(self, width: int, height: int) -> None:
        app = self.app
        ui = self.ui
        theme = ui.theme
        x, y, w, h = self._drawer_rect(width, height)
        ui.panel((x, y, w, h), "VISUALIZER SETTINGS")
        if ui.button("settings-close", (x + w - 40, y + 8, 30, 30), icon="close"):
            app.show_settings = False
        if ui.button("settings-look", (x + 14, y + 44, (w - 35) * 0.5, 32), label="LOOK", active=self.settings_tab == "look"):
            self.settings_tab = "look"
            self.settings_scroll = 0
        if ui.button("settings-effects", (x + 21 + (w - 35) * 0.5, y + 44, (w - 35) * 0.5, 32), label="EFFECTS", active=self.settings_tab == "effects"):
            self.settings_tab = "effects"
            self.settings_scroll = 0
        content_rect, max_scroll, content_height = self.settings_viewport(width, height)
        self.settings_content_rect = content_rect
        self.settings_max_scroll = max_scroll
        if ui.hover(content_rect) and ui.input.wheel:
            self.settings_scroll -= ui.input.wheel * 36.0
        self.settings_scroll = max(0.0, min(max_scroll, self.settings_scroll))
        ui.push_clip(content_rect)
        if self.settings_tab == "effects":
            self._effect_settings(x, y + 88 - self.settings_scroll, w, h - 88)
        else:
            self._look_settings(x, y + 88 - self.settings_scroll, w, h - 88)
        ui.pop_clip()
        if max_scroll > 0:
            view_h = content_rect[3]
            indicator_h = max(18.0, view_h * view_h / content_height)
            indicator_y = content_rect[1] + (view_h - indicator_h) * self.settings_scroll / max_scroll
            ui.r.rect(x + w - 5, indicator_y, 2, indicator_h, with_alpha(theme.accent, 0.7), radius=1)

    def _look_settings(self, x: float, y: float, w: float, _h: float) -> None:
        app = self.app
        ui = self.ui
        theme = ui.theme
        ui.label("PRESET", x + 16, y + 8, 10, theme.muted, font="display")
        if ui.button("preset-prev", (x + 14, y + 27, 34, 32), label="<"):
            app.cycle_preset(-1)
        preset_name = app.preset.get("name", "Preset")
        if ui.button("preset-next-name", (x + 54, y + 27, w - 108, 32), label=self._ellipsis(preset_name, 12, w - 126)):
            app.cycle_preset(1)
        if ui.button("preset-next", (x + w - 48, y + 27, 34, 32), label=">"):
            app.cycle_preset(1)

        ui.label("BAR PATH", x + 16, y + 76, 10, theme.muted, font="display")
        path = app.scene.current_path_shape()
        gap = 5.0
        button_w = (w - 28 - gap * 4) / 5
        for index, (shape, label) in enumerate(self.PATHS):
            if ui.button(
                f"path-{shape}",
                (x + 14 + index * (button_w + gap), y + 94, button_w, 31),
                label=label,
                active=path == shape,
            ):
                app.set_path_shape(shape)

        count = app.analyzer.config.bar_count
        ui.label(f"BAR COUNT   {count}", x + 16, y + 143, 11, theme.muted, font="mono")
        value, changed = ui.slider("bar-count", (x + 16, y + 163, w - 32, 12), count, 32, 256)
        if changed and int(round(value)) != count:
            app.set_bar_count(int(round(value)))

        ui.label(f"SHAKE   {app.config.shake:.2f}", x + 16, y + 193, 11, theme.muted, font="mono")
        value, changed = ui.slider("shake", (x + 16, y + 213, w - 32, 12), app.config.shake, 0.0, 2.0)
        if changed:
            app.set_visual_intensity(shake=value)
        ui.label(f"PULSE   {app.config.pulse:.2f}", x + 16, y + 243, 11, theme.muted, font="mono")
        value, changed = ui.slider("pulse", (x + 16, y + 263, w - 32, 12), app.config.pulse, 0.0, 2.0)
        if changed:
            app.set_visual_intensity(pulse=value)

        quality = int(round(app.config.render_scale * 100))
        if ui.button("quality", (x + 14, y + 299, (w - 35) * 0.5, 34), label=f"QUALITY {quality}%"):
            app.cycle_render_scale()
        if ui.button("fps-cap", (x + 21 + (w - 35) * 0.5, y + 299, (w - 35) * 0.5, 34), label=f"FPS CAP {app.config.fps_cap or 'OFF'}"):
            app.cycle_fps_cap()
        if ui.button("auto-hide", (x + 14, y + 342, (w - 35) * 0.5, 32), label="AUTO HIDE", active=app.config.autohide_ui):
            app.config.autohide_ui = not app.config.autohide_ui
            app.mark_settings_dirty()
        if ui.button("show-fps", (x + 21 + (w - 35) * 0.5, y + 342, (w - 35) * 0.5, 32), label="SHOW FPS", active=app.config.show_fps):
            app.config.show_fps = not app.config.show_fps
            app.mark_settings_dirty()

    def _effect_settings(self, x: float, y: float, w: float, _h: float) -> None:
        app = self.app
        ui = self.ui
        theme = ui.theme
        row_h = 55.0
        for index, (name, (parameter, minimum, maximum)) in enumerate(self.EFFECT_CONTROLS.items()):
            effect = app.renderer.get_effect(name)
            if effect is None:
                continue
            row_y = y + 10 + index * row_h
            if ui.button(
                f"effect-{name}",
                (x + 14, row_y, 104, 34),
                label=self.EFFECT_LABELS[name],
                active=effect.enabled,
            ):
                app.set_effect_enabled(name, not effect.enabled)
            value = float(effect.config.get(parameter, minimum))
            value, changed = ui.slider(
                f"effect-value-{name}",
                (x + 130, row_y + 10, w - 194, 12),
                value,
                minimum,
                maximum,
            )
            if changed:
                app.set_effect_param(name, parameter, value)
            digits = 3 if name == "rgb_split" else 2
            ui.label(f"{value:.{digits}f}", x + w - 16, row_y + 10, 10, theme.muted, font="mono", align="right")
        ui.label("Effects are applied in preset order.", x + 16, y + 348, 11, theme.muted)

    def _toast(self, width: int, height: int) -> None:
        app = self.app
        ui = self.ui
        alpha = min(1.0, app.toast_remaining * 2.0)
        text = self._ellipsis(app.toast_text, 13, min(560.0, width - 80.0))
        text_w, text_h = ui.r.measure(text, 13)
        w = text_w + 36
        x = (width - w) * 0.5
        ui.r.rect(x, 18, w, text_h + 22, with_alpha(ui.theme.panel, 0.94 * alpha), radius=10, border=1, border_color=with_alpha(ui.theme.accent, 0.45 * alpha))
        ui.label(text, width * 0.5, 29, 13, with_alpha(ui.theme.text, alpha), align="center")

    def _fps(self, width: int) -> None:
        ui = self.ui
        text = f"{self.app.fps:5.1f} FPS"
        ui.r.rect(width - 100, 14, 86, 25, (0.01, 0.02, 0.04, 0.62), radius=7)
        ui.label(text, width - 57, 21, 10, ui.theme.muted, font="mono", align="center")
