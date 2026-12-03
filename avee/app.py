"""Application lifecycle, event loop, and asynchronous track loading.

Importing this module is side-effect free. pygame, the window, GL resources and
mixer are initialized only by :func:`run`, which is intended for human use.
"""

from __future__ import annotations

import math
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from avee.audio.analyzer import AnalyzerConfig, SpectrumAnalyzer
from avee.audio.engine import AudioEngine
from avee.audio.library import Playlist, is_audio_file, scan_folder
from avee.config import AppConfig, initialize_window_size, save_settings
from avee.gfx.palette import choose_accent
from avee.gfx.renderer import Renderer
from avee.scene.preset import PresetError, available_presets, load_preset, resolve_preset
from avee.scene.scene import Scene
from avee.scene.state import SceneState
from avee.ui.overlay import PlayerOverlay
from avee.ui.theme import Theme
from avee.ui.widgets import UIContext, UIInput, UIRenderer
from avee.util.logging import get_logger

log = get_logger("app")


class AveeApp:
    """Running application. Construct only after pygame display initialization."""

    def __init__(self, pygame, config: AppConfig, files: list[str] | None = None) -> None:
        self.pygame = pygame
        self.config = config
        self.running = True
        sized_for_desktop = False
        if not config.window_initialized:
            info = pygame.display.Info()
            sized_for_desktop = initialize_window_size(config, info.current_w, info.current_h)
        self.window_size = (config.width, config.height)
        self.windowed_size = self.window_size
        self.fullscreen = False
        self.show_settings = False
        self.show_playlist = False
        self.ui_forced_hidden = False
        self.last_mouse_activity = time.monotonic()
        self.fps = 0.0
        self.toast_text = ""
        self.toast_remaining = 0.0
        self._settings_dirty = sized_for_desktop
        self._last_settings_save = time.monotonic()
        self._last_volume = max(0.1, config.volume)
        self._load_serial = 0
        self._load_future = None
        self._load_autoplay = True
        self.loading = False
        self.loading_path = ""
        self._touch_active = False
        self._touch_id = None
        self._touch_pos = (0.0, 0.0)
        self._touch_last = (0.0, 0.0)
        self._touch_scroll_candidate = False
        self._touch_scroll_armed = False
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="avee-decode")
        self.playlist = Playlist()
        self.engine = AudioEngine(config.mixer_rate, config.volume, config.vis_offset_ms)
        self._closed = False

        self._create_window()
        try:
            self.engine.initialize()
        except Exception as exc:
            log.warning("Audio device unavailable: %s", exc)
            self.notify(f"Audio unavailable: {exc}", 6.0)

        self.renderer = Renderer(*self.window_size, render_scale=config.render_scale)
        self.preset_paths = available_presets()
        self.preset = load_preset(resolve_preset(config.preset))
        self.preset_paths = available_presets()
        self.analyzer = self._make_analyzer()
        self.scene_state = SceneState()
        self.scene_state.shake_intensity = config.shake
        self.scene_state.pulse_intensity = config.pulse
        self.scene = Scene(self.preset, self.renderer)
        self.scene.on_track(None, self.scene_state)
        self.ui_renderer = UIRenderer(self.renderer.sprite, self.renderer.textcache)
        self.ui = UIContext(self.ui_renderer, Theme())
        self.overlay = PlayerOverlay(self, self.ui)
        self.ui.theme.accent = choose_accent(self.scene.palette)
        self._log_gl_info()

        initial_files = self._expand_paths(files or [])
        if initial_files:
            self.playlist.set_files(initial_files)
            if self.playlist.current:
                self.request_load(self.playlist.current, autoplay=False)
        if config.fullscreen:
            self.toggle_fullscreen()

    def _create_window(self) -> None:
        pg = self.pygame
        pg.display.gl_set_attribute(pg.GL_CONTEXT_MAJOR_VERSION, 3)
        pg.display.gl_set_attribute(pg.GL_CONTEXT_MINOR_VERSION, 3)
        pg.display.gl_set_attribute(pg.GL_CONTEXT_PROFILE_MASK, pg.GL_CONTEXT_PROFILE_CORE)
        pg.display.gl_set_attribute(pg.GL_DOUBLEBUFFER, 1)
        pg.display.gl_set_attribute(pg.GL_DEPTH_SIZE, 0)
        pg.display.gl_set_attribute(pg.GL_STENCIL_SIZE, 0)
        flags = pg.OPENGL | pg.DOUBLEBUF | pg.RESIZABLE
        try:
            pg.display.set_mode(self.window_size, flags, vsync=1 if self.config.vsync else 0)
        except pg.error:
            log.warning("OpenGL core profile unavailable; trying compatibility profile")
            pg.display.gl_set_attribute(pg.GL_CONTEXT_PROFILE_MASK, pg.GL_CONTEXT_PROFILE_COMPATIBILITY)
            pg.display.set_mode(self.window_size, flags, vsync=1 if self.config.vsync else 0)
        pg.display.set_caption("Avee Py — OpenGL Music Visualizer")
        pg.display.set_allow_screensaver(False)

    def _log_gl_info(self) -> None:
        from OpenGL import GL as gl

        vendor = gl.glGetString(gl.GL_VENDOR)
        renderer = gl.glGetString(gl.GL_RENDERER)
        version = gl.glGetString(gl.GL_VERSION)
        log.info(
            "OpenGL: %s | %s | %s",
            vendor.decode("utf-8", "replace") if vendor else "unknown vendor",
            renderer.decode("utf-8", "replace") if renderer else "unknown renderer",
            version.decode("utf-8", "replace") if version else "unknown version",
        )

    def _make_analyzer(self) -> SpectrumAnalyzer:
        audio = self.preset["audio"]
        self.config.bar_count = int(audio.get("bar_count", self.config.bar_count))
        self.config.fft_size = int(audio.get("fft_size", self.config.fft_size))
        return SpectrumAnalyzer(
            AnalyzerConfig(
                sample_rate=self.engine.sample_rate,
                fft_size=self.config.fft_size,
                bar_count=self.config.bar_count,
                low_hz=float(audio.get("low_hz", self.config.low_hz)),
                high_hz=float(audio.get("high_hz", self.config.high_hz)),
                smoothing=float(audio.get("smoothing", self.config.smoothing)),
                beat_sensitivity=float(audio.get("beat_sensitivity", self.config.beat_sensitivity)),
            )
        )

    @property
    def ui_visible(self) -> bool:
        if self.ui_forced_hidden:
            return False
        if not self.config.autohide_ui or not self.engine.is_playing:
            return True
        if self.show_settings or self.show_playlist or self.overlay.scrubbing or self._touch_active:
            return True
        return time.monotonic() - self.last_mouse_activity < 3.0

    def notify(self, text: str, duration: float = 3.0) -> None:
        self.toast_text = str(text)
        self.toast_remaining = float(duration)

    def mark_settings_dirty(self) -> None:
        self._settings_dirty = True

    def _save_settings(self, force: bool = False) -> None:
        now = time.monotonic()
        if self._settings_dirty and (force or now - self._last_settings_save >= 1.5):
            save_settings(self.config)
            self._settings_dirty = False
            self._last_settings_save = now

    @staticmethod
    def _expand_paths(paths: list[str]) -> list[str]:
        files: list[str] = []
        for raw in paths:
            path = Path(raw).expanduser()
            if path.is_dir():
                files.extend(scan_folder(path))
            elif path.is_file() and is_audio_file(path):
                files.append(str(path))
        return files

    def _enqueue_files(self, files: list[str], autoplay: bool = True) -> None:
        files = self._expand_paths(files)
        if not files:
            self.notify("No supported audio files found")
            return
        old_count = len(self.playlist.tracks)
        self.playlist.add_files(files)
        index = old_count if old_count else 0
        self.playlist.index = index
        selected = self.playlist.current
        if selected:
            self.request_load(selected, autoplay=autoplay)

    def open_files(self) -> None:
        """Open a native dialog. Called only by an explicit human UI action."""
        from avee.util.filedialog import choose_audio_files

        files = choose_audio_files(self.config.last_folder or None)
        if files:
            self._enqueue_files(files)

    def open_folder(self) -> None:
        """Open a native dialog. Called only by an explicit human UI action."""
        from avee.util.filedialog import choose_folder

        folder = choose_folder(self.config.last_folder or None)
        if folder:
            self._enqueue_files([folder])

    def play_recent(self, path: str) -> None:
        if not Path(path).is_file():
            self.notify("Track no longer exists")
            self.config.recent_files = [item for item in self.config.recent_files if item != path]
            self.mark_settings_dirty()
            return
        if path not in self.playlist.tracks:
            self.playlist.add_files([path])
        index = self.playlist.tracks.index(path)
        self.playlist.index = index
        self.request_load(path, autoplay=True)

    def request_load(self, path: str, autoplay: bool = True) -> None:
        if not self.engine.initialized:
            self.notify("Cannot decode audio without an audio device", 5.0)
            return
        self._load_serial += 1
        serial = self._load_serial
        self.loading = True
        self.loading_path = str(path)
        self._load_autoplay = bool(autoplay)
        self._load_future = self.executor.submit(self.engine.decode, self.loading_path)
        self._load_future._avee_serial = serial  # local Future, used only to reject stale results
        self.renderer.fade = min(self.renderer.fade, 0.72)
        self.notify("Loading " + Path(path).name, 1.5)

    def _poll_loading(self) -> None:
        future = self._load_future
        if future is None or not future.done():
            return
        self._load_future = None
        serial = getattr(future, "_avee_serial", -1)
        if serial != self._load_serial:
            return
        self.loading = False
        try:
            track = future.result()
        except Exception as exc:
            log.warning("Could not load %s: %s", self.loading_path, exc)
            self.notify(f"Could not load track: {exc}", 5.0)
            return
        try:
            self.engine.play_track(track, autoplay=self._load_autoplay)
        except Exception as exc:
            log.warning("Could not start %s: %s", self.loading_path, exc)
            self.notify(f"Could not play track: {exc}", 5.0)
            # The engine retains the decoded track in a paused, recoverable
            # state; keep analysis and visuals on that same track.
            self.analyzer.set_track(track.mono, track.sample_rate)
            self.scene.on_track(track, self.scene_state)
            self.ui.theme.accent = choose_accent(self.scene.palette)
            self.renderer.reset_effect_history()
            return
        self.analyzer.set_track(track.mono, track.sample_rate)
        self.scene.on_track(track, self.scene_state)
        self.ui.theme.accent = choose_accent(self.scene.palette)
        self.renderer.reset_effect_history()
        self.renderer.fade = 0.25
        self.config.remember_file(track.path)
        self.mark_settings_dirty()
        self.last_mouse_activity = time.monotonic()

    def play_index(self, index: int) -> None:
        path = self.playlist.play_index(index)
        if path:
            self.request_load(path, autoplay=True)

    def next_track(self, automatic: bool = False) -> None:
        path = self.playlist.next(automatic=automatic)
        if path:
            self.request_load(path, autoplay=True)
        elif automatic:
            self.seek(0)

    def previous_track(self) -> None:
        if self.engine.position > 4.0 and self.engine.has_track:
            self.seek(0.0)
            return
        path = self.playlist.previous()
        if path:
            self.request_load(path, autoplay=True)

    def toggle_pause(self) -> None:
        try:
            self.engine.toggle_pause()
        except Exception as exc:
            log.warning("Playback toggle failed: %s", exc)
            self.notify(f"Playback failed: {exc}", 5.0)
        self.last_mouse_activity = time.monotonic()

    def seek(self, seconds: float) -> None:
        try:
            self.engine.seek(seconds)
        except Exception as exc:
            log.warning("Seek failed: %s", exc)
            self.notify(f"Seek failed: {exc}", 5.0)
        self.analyzer.reset()
        self.renderer.reset_effect_history()

    def set_volume(self, volume: float) -> None:
        volume = max(0.0, min(1.0, float(volume)))
        self.config.volume = volume
        self.engine.set_volume(volume)
        if volume > 0.001:
            self._last_volume = volume
        self.mark_settings_dirty()

    def toggle_mute(self) -> None:
        if self.config.volume > 0.001:
            self._last_volume = self.config.volume
            self.set_volume(0.0)
        else:
            self.set_volume(self._last_volume)

    def cycle_repeat(self) -> None:
        modes = ("off", "all", "one")
        self.playlist.repeat = modes[(modes.index(self.playlist.repeat) + 1) % len(modes)]

    def toggle_settings(self) -> None:
        self.show_settings = not self.show_settings
        if self.show_settings:
            self.show_playlist = False

    def toggle_playlist(self) -> None:
        self.show_playlist = not self.show_playlist
        if self.show_playlist:
            self.show_settings = False

    def cycle_preset(self, direction: int = 1) -> None:
        self.preset_paths = available_presets()
        if not self.preset_paths:
            self.notify("No presets found")
            return
        current_path = Path(self.preset.get("path", ""))
        try:
            index = self.preset_paths.index(current_path)
        except ValueError:
            index = 0
        path = self.preset_paths[(index + direction) % len(self.preset_paths)]
        self.apply_preset(path)

    def apply_preset(self, path: str | Path) -> None:
        try:
            preset = load_preset(path)
        except PresetError as exc:
            log.warning("%s", exc)
            self.notify(str(exc), 5.0)
            return
        self.preset = preset
        self.analyzer = self._make_analyzer()
        if self.engine.track is not None:
            self.analyzer.set_track(self.engine.track.mono, self.engine.track.sample_rate)
        self.scene.set_preset(preset, self.scene_state)
        self.scene_state.shake_intensity = self.config.shake
        self.scene_state.pulse_intensity = self.config.pulse
        self.ui.theme.accent = choose_accent(self.scene.palette)
        self.config.preset = Path(preset["path"]).stem
        self.renderer.reset_effect_history()
        self.renderer.fade = 0.45
        self.mark_settings_dirty()
        self.notify(preset["name"])

    def set_path_shape(self, shape: str) -> None:
        self.scene.set_path_shape(shape)
        self.renderer.reset_effect_history()

    def cycle_path(self) -> None:
        shapes = [shape for shape, _label in PlayerOverlay.PATHS]
        current = self.scene.current_path_shape()
        index = shapes.index(current) if current in shapes else 0
        self.set_path_shape(shapes[(index + 1) % len(shapes)])
        self.notify("Path: " + self.scene.current_path_shape().title(), 1.4)

    def set_bar_count(self, count: int) -> None:
        count = max(32, min(256, int(count)))
        if count == self.analyzer.config.bar_count:
            return
        self.preset["audio"]["bar_count"] = count
        self.config.bar_count = count
        self.analyzer = self._make_analyzer()
        if self.engine.track is not None:
            self.analyzer.set_track(self.engine.track.mono, self.engine.track.sample_rate)
        self.mark_settings_dirty()

    def set_visual_intensity(self, shake: float | None = None, pulse: float | None = None) -> None:
        if shake is not None:
            self.config.shake = max(0.0, min(2.0, float(shake)))
        if pulse is not None:
            self.config.pulse = max(0.0, min(2.0, float(pulse)))
        self.scene_state.shake_intensity = self.config.shake
        self.scene_state.pulse_intensity = self.config.pulse
        self.mark_settings_dirty()

    def set_effect_enabled(self, name: str, enabled: bool) -> None:
        effect = self.renderer.get_effect(name)
        if effect is not None:
            effect.enabled = bool(enabled)
            effect.config["enabled"] = bool(enabled)
            effect.reset()

    @staticmethod
    def _effect_value(name: str, parameter: str, value: float) -> float:
        if parameter in {"saturation", "amount", "intensity", "mix", "decay"}:
            return max(0.0, float(value))
        return float(value)

    def set_effect_param(self, name: str, parameter: str, value: float) -> None:
        effect = self.renderer.get_effect(name)
        if effect is not None:
            effect.config[parameter] = self._effect_value(name, parameter, value)

    def cycle_render_scale(self) -> None:
        choices = (0.5, 0.75, 1.0, 1.25)
        current = min(range(len(choices)), key=lambda index: abs(choices[index] - self.config.render_scale))
        self.config.render_scale = choices[(current + 1) % len(choices)]
        self.renderer.render_scale = self.config.render_scale
        self.renderer.resize(*self.window_size)
        self.mark_settings_dirty()

    def cycle_fps_cap(self) -> None:
        choices = (60, 120, 0)
        try:
            index = choices.index(self.config.fps_cap)
        except ValueError:
            index = 0
        self.config.fps_cap = choices[(index + 1) % len(choices)]
        self.mark_settings_dirty()

    def toggle_fullscreen(self) -> None:
        pg = self.pygame
        self.fullscreen = not self.fullscreen
        if self.fullscreen:
            self.windowed_size = self.window_size
            size = (pg.display.Info().current_w, pg.display.Info().current_h)
            flags = pg.OPENGL | pg.DOUBLEBUF | pg.NOFRAME
        else:
            size = self.windowed_size
            flags = pg.OPENGL | pg.DOUBLEBUF | pg.RESIZABLE
        try:
            pg.display.set_mode(size, flags, vsync=1 if self.config.vsync else 0)
        except pg.error as exc:
            self.fullscreen = not self.fullscreen
            self.notify(f"Fullscreen failed: {exc}", 5.0)
            return
        self.window_size = (max(1, size[0]), max(1, size[1]))
        self.renderer.resize(*self.window_size)

    def _handle_key(self, event) -> None:
        pg = self.pygame
        key = event.key
        if key == pg.K_ESCAPE:
            if self.show_settings or self.show_playlist:
                self.show_settings = self.show_playlist = False
            elif self.fullscreen:
                self.toggle_fullscreen()
            else:
                self.running = False
        elif key == pg.K_SPACE:
            self.toggle_pause()
        elif key == pg.K_LEFT:
            self.seek(self.engine.position - (15.0 if event.mod & pg.KMOD_SHIFT else 5.0))
        elif key == pg.K_RIGHT:
            self.seek(self.engine.position + (15.0 if event.mod & pg.KMOD_SHIFT else 5.0))
        elif key == pg.K_UP:
            self.set_volume(self.config.volume + 0.05)
        elif key == pg.K_DOWN:
            self.set_volume(self.config.volume - 0.05)
        elif key == pg.K_o:
            self.open_files()
        elif key in {pg.K_f, pg.K_F11}:
            self.toggle_fullscreen()
        elif key == pg.K_h:
            self.ui_forced_hidden = not self.ui_forced_hidden
            self.last_mouse_activity = time.monotonic()
        elif key == pg.K_TAB:
            self.cycle_path()
        elif key == pg.K_p:
            self.toggle_playlist()
        elif key == pg.K_s:
            self.toggle_settings()
        elif key == pg.K_n:
            self.next_track()
        elif key == pg.K_b:
            self.previous_track()

    def _touch_position(self, event) -> tuple[float, float]:
        return (
            max(0.0, min(self.window_size[0], float(event.x) * self.window_size[0])),
            max(0.0, min(self.window_size[1], float(event.y) * self.window_size[1])),
        )

    def _events(self, data: UIInput) -> None:
        pg = self.pygame
        dropped: list[str] = []
        touch_frame = False
        for event in pg.event.get():
            if event.type == pg.QUIT:
                self.running = False
            elif event.type == pg.KEYDOWN:
                self._handle_key(event)
            elif event.type == pg.VIDEORESIZE and not self.fullscreen:
                self.window_size = (max(1, event.w), max(1, event.h))
                self.windowed_size = self.window_size
                self.config.window_initialized = True
                self.renderer.resize(*self.window_size)
            elif event.type == pg.FINGERDOWN:
                touch_frame = True
                if self._touch_active:
                    continue
                self._touch_active = True
                self._touch_id = event.finger_id
                self._touch_pos = self._touch_position(event)
                self._touch_last = self._touch_pos
                self._touch_scroll_candidate = self.show_settings and self.overlay.settings_content_contains(*self._touch_pos)
                self._touch_scroll_armed = False
                data.pressed = True
                data.down = True
                data.x, data.y = self._touch_pos
                self.last_mouse_activity = time.monotonic()
            elif event.type == pg.FINGERMOTION:
                touch_frame = True
                if not self._touch_active or event.finger_id != self._touch_id:
                    continue
                position = self._touch_position(event)
                if self._touch_scroll_armed and self.show_settings and self.ui.active_key is None:
                    self.overlay.scroll_settings(self._touch_last[1] - position[1])
                self._touch_pos = position
                self._touch_last = position
                data.down = True
                data.x, data.y = position
                self.last_mouse_activity = time.monotonic()
            elif event.type == pg.FINGERUP:
                touch_frame = True
                if not self._touch_active or event.finger_id != self._touch_id:
                    continue
                self._touch_pos = self._touch_position(event)
                data.released = True
                data.down = False
                data.x, data.y = self._touch_pos
                self._touch_active = False
                self._touch_id = None
                self._touch_scroll_candidate = False
                self._touch_scroll_armed = False
                self.last_mouse_activity = time.monotonic()
            elif event.type == pg.MOUSEMOTION:
                self.last_mouse_activity = time.monotonic()
            elif event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
                data.pressed = True
                self.last_mouse_activity = time.monotonic()
            elif event.type == pg.MOUSEBUTTONUP and event.button == 1:
                data.released = True
            elif event.type == pg.MOUSEWHEEL:
                data.wheel += event.y
            elif event.type == pg.DROPFILE:
                dropped.append(event.file)
        if dropped:
            self._enqueue_files(dropped)
        if touch_frame or self._touch_active:
            data.x, data.y = self._touch_pos
            if self._touch_active and not data.released:
                data.down = True
            if self._touch_scroll_armed:
                # Once a drag-scroll owns the gesture, new presses must not
                # capture sliders or buttons that pass under the finger.
                data.pressed = False
        else:
            mouse = pg.mouse.get_pos()
            data.x, data.y = float(mouse[0]), float(mouse[1])
            data.down = bool(pg.mouse.get_pressed(3)[0])

    def _update_touch_scroll(self) -> None:
        """Arm drag-to-scroll only after UI hit-testing captured (or skipped) the touch."""
        if self._touch_active and self._touch_scroll_candidate and self.show_settings:
            self._touch_scroll_armed = self.ui.active_key is None
        else:
            self._touch_scroll_armed = False

    def run(self) -> int:
        pg = self.pygame
        clock = pg.time.Clock()
        while self.running:
            frame_ms = clock.tick(self.config.fps_cap) if self.config.fps_cap else clock.tick()
            dt = min(0.1, max(1.0 / 1000.0, frame_ms / 1000.0))
            self.fps += ((1000.0 / max(1, frame_ms)) - self.fps) * min(1.0, dt * 5.0)
            data = UIInput()
            self._events(data)
            if not self.running:
                break
            self._poll_loading()
            self.engine.update()
            if self.engine.consume_ended():
                self.next_track(automatic=True)

            position = self.engine.visual_position if self.engine.has_track else 0.0
            frame = self.analyzer.update(position, dt, playing=self.engine.is_playing)
            self.scene_state.update(frame, dt, self.renderer.render_size, position)
            self.scene.update(self.scene_state)
            self.renderer.fade += (1.0 - self.renderer.fade) * (1.0 - math.exp(-5.0 * dt))
            self.renderer.render(self.scene, self.scene_state)
            self.overlay.render(data)
            self._update_touch_scroll()
            pg.display.flip()
            self.toast_remaining = max(0.0, self.toast_remaining - dt)
            self._save_settings()
        return 0

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        self.config.width, self.config.height = self.windowed_size
        self.config.fullscreen = self.fullscreen
        self._save_settings(force=True)
        self._load_serial += 1
        self.executor.shutdown(wait=True, cancel_futures=True)
        self.engine.close()
        if hasattr(self, "scene"):
            self.scene.dispose()
        if hasattr(self, "ui_renderer"):
            self.ui_renderer.dispose()
        if hasattr(self, "renderer"):
            self.renderer.dispose()
        self.pygame.display.set_allow_screensaver(True)


def run(config: AppConfig | None = None, files: list[str] | None = None) -> int:
    """Create the actual app. Human execution only; never call in agent tests."""
    import pygame

    config = (config or AppConfig()).sanitize()
    pygame.init()
    app = None
    try:
        app = AveeApp(pygame, config, files)
        return app.run()
    finally:
        if app is not None:
            app.close()
        pygame.quit()
