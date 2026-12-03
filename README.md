# Avee Py

A complete Avee Player-style desktop music player and visualizer written with **pygame**, **numpy**, and **OpenGL 3.3**. The scene, particles, album art, post-processing, and interface are GPU-rendered; audio analysis uses numpy FFTs.

## Features

- WAV, MP3, OGG, and FLAC playback through SDL_mixer (codec support depends on the installed SDL_mixer).
- Uniform, accurate seeking by replaying predecoded PCM from the requested sample offset.
- Log-spaced spectrum bands, attack/release smoothing, peak hold, spectral-flux beats, and bass/mid/treble energy.
- Circle, horizontal line, polygon, track-initial letter, and vortex bar paths.
- Bars, rounded bars, sharp bars, and spectrum-line segment renderers with gradients, mirroring, and peak dots.
- Embedded cover art and metadata when `mutagen` is installed; deterministic generated artwork and filename fallbacks otherwise.
- Beat particles, camera shake, album pulse, and palette-aware backgrounds.
- Color correction, separable blur, feedback motion blur, RGB split, multi-scale bloom, and mirror effects.
- Start screen, recent tracks, full transport, seek/volume controls, playlist, settings drawer, drag-and-drop, and five built-in presets.
- Touch-screen taps and drags for controls, including drag-to-scroll in the settings drawer.
- Borderless fullscreen, resizable window, render-scale control, auto-hiding UI, and persisted settings.
- First launch opens at half the desktop width and height (one quarter of the desktop area); later launches restore the last window size.

## Install and run

Python 3.11+ is recommended (the project was developed with Python 3.12).

```powershell
cd C:\Users\seewo\Music\flb
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python main.py
```

`requirements.txt` installs the three required packages and `mutagen`. `soundfile` is an optional alternative decoder; uncomment it in the requirements file before installing if desired. Without it, pygame decodes audio at the mixer sample rate.

Examples:

```powershell
python main.py "D:\Music\song.flac"
python main.py "D:\Music" --preset 04_polygon_vortex --render-scale 0.75
python main.py --preset 02_spectrum_line --width 1600 --height 900
```

Files supplied on the command line are loaded **paused**. Opening or dropping music from the interface starts playback. Starting with no files shows the animated start screen and never autoplays.

On first launch the window opens at half the desktop width and height, which is one quarter of the desktop area. The size is saved afterward and manual resizes are respected. Passing `--width` and/or `--height` overrides the adaptive size.

### Audio format notes

WAV, MP3, OGG, and FLAC are the supported input formats, subject to the codecs in your SDL_mixer build. M4A/AAC is not part of the supported pipeline. Very long tracks require enough RAM for their decoded stereo PCM data.

## Controls

| Input | Action |
|---|---|
| Space | Play / pause |
| Left / Right | Seek backward / forward 5 seconds |
| Shift + Left / Right | Seek 15 seconds |
| Up / Down | Volume |
| O | Open audio files |
| F or F11 | Toggle borderless fullscreen |
| H | Force-hide/show all player controls |
| Tab | Cycle bar path |
| P | Playlist drawer |
| S | Settings drawer |
| N / B | Next / previous track |
| Esc | Close drawer, leave fullscreen, or quit |
| Mouse drag on seek bar | Preview position; seek on release |
| Mouse wheel over playlist | Scroll |
| Touch tap on a control | Activate a button or tab |
| Touch drag on a slider | Adjust the slider value |
| Touch drag in Visualizer Settings | Scroll the settings list |
| Drag files/folders onto window | Add and play |

The transport also provides previous/play/next, volume/mute, playlist, settings, and fullscreen buttons. Settings contain preset/path controls, bar count, shake/pulse intensity, render quality, FPS cap, and all six effect controls. If the window is resized smaller, touch-drag anywhere in the settings content area to scroll to clipped controls; mouse wheels continue to work.

## Presets

Built-in JSON presets live in `assets/presets/`:

1. **Neon Orbit** — circular mirrored bars, bloom, RGB split, and beat particles.
2. **Spectrum Line** — a clean horizontal spectrum and line overlay.
3. **Letter Pulse** — bars follow the current track's initial.
4. **Polygon Vortex** — rotating polygon and spiral renderers with a synthwave background.
5. **Minimal Mono** — restrained monochrome line spectrum.

Use `--preset NAME`, the settings drawer, or pass a preset JSON path. Preset changes are live. Text elements support `{title}`, `{artist}`, `{time}`, `{duration}`, and `{position}` placeholders.

## Settings and resources

On Windows, settings are saved to `%APPDATA%\AveePy\settings.json`. Other platforms use `~/.config/aveepy/settings.json` (or `$XDG_CONFIG_HOME/aveepy/settings.json`). Window size, volume, recent tracks, preset, quality, and visual preferences are persisted. Existing settings from older versions are migrated once to the desktop-relative window size.

Bundled fonts are in `assets/fonts/`; their notices are preserved in `assets/fonts/LICENSES.html`. The `avee-music-player-reverse-master/` directory is reference material only and is not part of the application. The previous implementation is archived in `legacy/`.

## Headless checks and classroom policy

**Agents and automated checks must never open a window, GL context, audio device, sound, or native file dialog.** Only a human running `python main.py` may start the graphical application. All pygame initialization is lazy and importing `main` or `avee.*` has no window/audio side effects.

Safe verification:

```powershell
$env:SDL_VIDEODRIVER = "dummy"
$env:SDL_AUDIODRIVER = "dummy"
$env:PYGAME_HIDE_SUPPORT_PROMPT = "1"
python -m pip install pytest
python -m compileall main.py avee
python -m pytest tests
python -c "import avee.app, avee.audio.analyzer, avee.gfx.paths"
python main.py --self-test
```

`--self-test` performs pure logic checks and does not initialize pygame, OpenGL, or audio. Do not substitute a normal `python main.py` invocation in automation.

## Manual visual/audio QA

These checks require a human-run application and are intentionally not automated:

1. Load each supported format; verify metadata, missing-tag fallback, and embedded/generated cover art.
2. Play/pause, seek while playing and paused, drag the seek bar, adjust/mute volume, and verify auto-advance/repeat/shuffle.
3. Select all five presets and cycle all five paths; test the letter path with several track names.
4. Toggle every effect and move its slider; check for flicker and reset artifacts after seeks and track changes.
5. Resize repeatedly, enter/leave fullscreen, hide/show UI, and verify text remains crisp. On a fresh settings file, confirm the initial window is one quarter of the desktop area.
6. On a touch screen, shrink the window manually, open Visualizer Settings, drag the content to scroll, and drag each clipped slider without the drawer scrolling instead.
7. Test missing/corrupt files, files without covers, empty folders, and unavailable optional dependencies.
8. Check the console for GL errors and assess performance on the target GPU. Lower render quality or disable motion blur/bloom if needed.

## Troubleshooting

- **OpenGL/shader error:** update the graphics driver. A GL 3.3 context and GLSL 330 support are required. The startup log prints vendor, renderer, and version.
- **No audio device / decoding error:** confirm the desktop audio device works and the file codec is supported by SDL_mixer. The visual application reports loading failures in a toast and log.
- **Poor performance:** select 50% or 75% quality, cap FPS at 60, and disable bloom/motion blur. Integrated GPUs benefit most from lower render scale.
- **Missing tags or cover:** install `mutagen`; otherwise filename metadata and generated cover art are intentional fallbacks.
