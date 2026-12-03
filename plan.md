# Avee Player Clone — Rebuild Plan

## 1. Goal

Rewrite the existing single-file CPU visualizer into a complete, GPU-accelerated Avee Player-style music player using **pygame** (window, input, audio) and **OpenGL 3.3** (visuals, UI, effects).

The new entry point is `main.py`; the old `main_program.py` is kept as legacy reference only until parity is reached, then removed or archived.

## 2. Hard constraint: agents must never open a window or play sound

This project may be worked on in a classroom environment. Automated agents are **prohibited** from causing pygame to:

- create a visible or hidden window,
- create an OpenGL context,
- initialize an audio device,
- play audio,
- open dialogs.

Consequences for the design:

- `main.py` is never run by an agent during development.
- All agent verification is headless and silent.
- All pygame initialization is lazy and happens only inside `run()` after explicit CLI validation.
- Importing `avee.*` modules must be side-effect free: no `pygame.init()`, no `display.set_mode()`, no `mixer.init()`, no file dialogs.
- Tests must set `SDL_VIDEODRIVER=dummy`, `SDL_AUDIODRIVER=dummy`, and `PYGAME_HIDE_SUPPORT_PROMPT=1`, and must not call display or mixer APIs.
- The app starts idle with no autoplay and no startup sound; only a human launching `main.py` creates a window and enables audio.
- Automated visual screenshots are not part of the agent workflow. Visual QA is done manually by a human.
- Agent-safe checks are limited to compilation, imports, static checks, and pure-logic unit tests.

A human-run `python main.py` is the only way the finished app opens its window and plays music.

## 3. Environment snapshot

- Python 3.12
- pygame 2.6.1 installed
- PyOpenGL 3.1.10 installed
- numpy 2.5.3 installed
- `soundfile` and `mutagen` are currently missing
- tkinter 8.6 available (file dialog)
- no ffmpeg on PATH
- GPU: Intel UHD Graphics 630 (OpenGL 3.3+ capable)

## 4. Dependencies

Required:

```text
pygame>=2.6
PyOpenGL>=3.1
numpy>=1.26
```

Recommended / optional, with graceful fallbacks:

```text
mutagen>=1.47       # tags and embedded cover art; generated art fallback otherwise
soundfile>=0.12     # faster off-thread decode and original-sample-rate analysis, optional
pytest>=8           # tests only
```

If `soundfile` is unavailable, decode and analysis use pygame's `Sound` plus `pygame.sndarray`. If `mutagen` is unavailable, title/artist come from the filename and cover art is generated procedurally.

## 5. Project structure

```text
flb/
├─ main.py                         # thin argparse entry; calls avee.app.run()
├─ requirements.txt
├─ README.md                       # setup, controls, classroom/headless policy
├─ .gitignore
├─ assets/
│  ├─ fonts/                       # Orbitron, Orkney, NotoMono, GreatVibes (+ licenses)
│  ├─ presets/
│  │  ├─ 01_neon_orbit.json
│  │  ├─ 02_spectrum_line.json
│  │  ├─ 03_letter_pulse.json
│  │  ├─ 04_polygon_vortex.json
│  │  └─ 05_minimal_mono.json
│  └─ icons/                       # optional PNG fallbacks, if any
├─ avee/
│  ├─ __init__.py                  # version only; no pygame init
│  ├─ app.py                       # run(): pygame/GL setup, main loop, state, resize/fullscreen
│  ├─ config.py                    # AppConfig, CLI overrides, settings load/save
│  ├─ audio/
│  │  ├─ __init__.py
│  │  ├─ clock.py                  # pure PlaybackClock: play/pause/seek math, testable
│  │  ├─ engine.py                 # Sound/Channel playback, seek by PCM slice, volume, end events
│  │  ├─ analyzer.py               # pure numpy FFT, log bands, smoothing, peaks, beat flux, energy
│  │  ├─ metadata.py               # mutagen tags/cover; generated cover fallback
│  │  └─ library.py                # folder scan, playlist, next/prev/shuffle/repeat
│  ├─ scene/
│  │  ├─ __init__.py
│  │  ├─ scene.py                  # builds/updates elements from preset, draw order
│  │  ├─ state.py                  # shared animation state: shake, zoom, palette, transitions
│  │  └─ preset.py                 # preset schema, defaults, validation, loader
│  ├─ gfx/
│  │  ├─ __init__.py
│  │  ├─ gl.py                     # shader compile/link, VAO/VBO, textures, FBO, GL errors
│  │  ├─ renderer.py               # scene FBO, ping-pong effect chain, bloom, final composite
│  │  ├─ camera.py                 # projection, viewport, beat shake/zoom
│  │  ├─ background.py             # animated gradient / blurred-cover backdrop
│  │  ├─ palette.py                # cover color extraction
│  │  ├─ paths.py                  # HorizontalLine/Circle/SidedPolygon/Letter/Vortex samplers
│  │  ├─ textcache.py              # pygame.freetype surface -> GL texture LRU cache
│  │  ├─ elements/
│  │  │  ├─ __init__.py
│  │  │  ├─ base.py                # Element protocol, transforms, blend modes
│  │  │  ├─ bars.py                # Bars/SharpBars/RoundBars/Line segment renderers
│  │  │  ├─ cover.py               # album-art disc/rect, rotation, beat pulse, borders
│  │  │  ├─ text.py                # title/artist/time text elements
│  │  │  └─ particles.py           # instanced beat particles
│  │  ├─ effects/
│  │  │  ├─ __init__.py            # effect registry: create_effect(name)
│  │  │  ├─ base.py                # Effect interface, ping-pong application
│  │  │  ├─ bloom.py               # threshold + downsample blur + additive composite
│  │  │  ├─ blur.py                # separable gaussian
│  │  │  ├─ motion_blur.py         # directional/feedback blur driven by camera motion
│  │  │  ├─ rgb_split.py           # Avee-style channel split
│  │  │  ├─ mirror.py
│  │  │  └─ color.py               # saturation, contrast, tint, vignette
│  │  └─ shaders/                  # GLSL 330 source files (not embedded strings)
│  │     ├─ fullscreen.vert
│  │     ├─ bars.vert / bars.frag
│  │     ├─ image.vert / image.frag
│  │     ├─ particle.vert / particle.frag
│  │     ├─ background.frag
│  │     ├─ blur.frag
│  │     ├─ bloom_threshold.frag
│  │     ├─ bloom_blur.frag
│  │     ├─ bloom_composite.frag
│  │     ├─ motion_blur.frag
│  │     ├─ rgb_split.frag
│  │     ├─ mirror.frag
│  │     ├─ color_correct.frag
│  │     └─ composite.frag
│  ├─ ui/
│  │  ├─ __init__.py
│  │  ├─ theme.py                  # colors, fonts, spacing, palette-aware accent
│  │  ├─ icons.py                  # play/pause/next/volume/folder icons drawn in GL
│  │  ├─ widgets.py                # button, toggle, slider, panel, track row, tooltip
│  │  └─ overlay.py                # transport bar, seek/volume, settings, playlist
│  └─ util/
│     ├─ __init__.py
│     ├─ mathx.py                  # clamp/lerp/exp-damp/easing
│     ├─ colors.py                 # RGBA/hex/HSV/gradient helpers
│     ├─ logging.py
│     └─ filedialog.py             # tkinter open dialog (human-triggered only)
├─ tests/
│  ├─ conftest.py                  # dummy SDL env; synthetic WAV generator
│  ├─ test_analyzer.py
│  ├─ test_paths.py
│  ├─ test_presets.py
│  └─ test_clock.py
└─ legacy/
   └─ main_program.py              # old file; removed after parity
```

Runtime settings are not committed: `%APPDATA%\AveePy\settings.json` on Windows, `~/.config/aveepy/settings.json` elsewhere.

## 6. Rendering pipeline

```text
Preset JSON -> Scene -> elements (backdrop, cover, bars, particles, text)
                              |
                              v
                       scene FBO (RGBA)
                              |
   color -> blur -> motion blur -> RGB split -> bloom -> mirror
                              |
                              v
             composite (vignette/optional FXAA) -> window
                              |
             UI overlay drawn last, in screen space
```

- OpenGL 3.3 core, GLSL 330. Pygame sets GL attributes before creating the window; PyOpenGL issues commands.
- Render scale configurable (default 1.0); bloom at half/quarter resolution; half-res blur.
- **Bars:** `paths.py` computes position/normal/tangent arrays; each segment renderer draws one instanced quad batch. Fragment shaders implement sharp/round bar shapes with SDF anti-aliasing; `Line` is a CPU-expanded triangle strip. Gradients, mirror, peak dots, and reaction softness/delay are supported.
- **Cover:** textured quad with circle/rounded-rect mask, border ring, rotation, beat pulse. Generated fallback art uses a deterministic palette from title/artist.
- **Background:** cover-derived palette gradient plus pre-blurred cover backdrop, or preset gradient mode. Blurred cover is pre-rendered on load, not per frame.
- **Particles:** numpy-updated positions; instanced soft quads; additive blend; beat bursts; capped count.
- **Effects:** ping-pong FBOs in preset order. Motion-blur and bloom history reset on seek/track change/preset change/resize.
- **UI:** native GL immediate-mode widgets and cached text textures, drawn after effects so it stays crisp. Borderless fullscreen preserves the GL context.
- **Resize:** recreate FBO textures only; layout recalculated from viewport. Font textures stay cached.

## 7. Audio pipeline

```text
file -> decode/load (worker thread) -> PCM int16 + metadata + cover
                                              |
                                        pygame Sound/Channel
                                              |
                                       playback clock (seek-aware)
                                              |
                               FFT @ 44.1 kHz -> smoothing/peaks/beat
                                              |
                                        AudioFrame
```

`AudioFrame` exposes: `time`, `rms`, `bars[]`, `peaks[]`, `bass/mid/treble`, `beat`, `beat_strength`, `beat_phase`.

Analysis:

- Hann window, rfft, log-spaced bands 35 Hz–17.5 kHz, dB normalization, optional A-weighting.
- Attack/release smoothing; peak hold and decay; optional reaction delay accumulator; mirror/repeat sample modes.
- Spectral-flux and RMS beat detection with refractory window; smoothed beat strength.
- Idle mode synthesizes a gentle demo signal so the scene is alive with no track loaded.
- Pure numpy analyzer, no pygame dependency, fully unit-testable.

Playback:

- Preferred path: `pygame.mixer.Sound(path)` + `pygame.sndarray.array(sound)` to obtain PCM at mixer rate.
- Optional `soundfile` path decodes off-thread for faster loading and original rate; falls back cleanly.
- Seek is implemented uniformly by replaying the PCM from the target sample offset (works for WAV/MP3/OGG/FLAC, unlike `mixer.music.set_pos`).
- `PlaybackClock` is pure logic: base offset, monotonic elapsed time, pause/freeze, channel-position reconciliation, configurable visual offset.
- Auto-advance on channel end; next/previous; volume persisted.
- Supported formats: those handled by SDL_mixer (WAV, MP3, OGG, FLAC). M4A/AAC is documented as unsupported without an optional ffmpeg step.

## 8. Player UI

- Bottom glass transport bar: prev / play-pause / next, title-artist, seek slider with elapsed/total time, volume, playlist, settings, fullscreen.
- Right settings drawer: effect toggles/sliders, path shape, bar count, preset selector, shake/pulse intensity, FPS.
- Playlist drawer: recent/folder scan, current highlight, click to play, auto-advance, shuffle/repeat.
- Start screen with drop-zone hint and recent tracks; no autoplay.
- Auto-hide controls while playing; mouse movement restores.
- Shortcuts: `Space` play/pause, arrows seek, `O` open, `F` fullscreen, `H` hide UI, `Tab` path mode, `Esc` exit fullscreen/quit.
- Drag-and-drop files; tkinter file dialog only on explicit human action.
- Settings saved on change/exit.

## 9. Preset schema

```json
{
  "name": "Neon Orbit",
  "audio": { "bar_count": 144, "fft_size": 2048, "smoothing": 0.82 },
  "background": { "mode": "cover_blur", "dim": 0.55, "vignette": 0.55 },
  "elements": [
    { "type": "cover", "shape": "circle", "radius": 0.145, "spin": 0.25, "beat_scale": 0.06 },
    { "type": "bars", "path": { "shape": "circle", "radius": 0.23 },
      "segments": [
        { "renderer": "bars", "color_from": "#00e5ff", "color_to": "#ff3df0",
          "width": 0.004, "height": 0.23, "mirror": true }
      ] },
    { "type": "particles", "count": 256, "spawn": "beat" },
    { "type": "text", "text": "{title}", "position": [0.06, 0.08] }
  ],
  "effects": [
    { "type": "color", "saturation": 1.1, "contrast": 1.05 },
    { "type": "blur", "amount": 0.15, "mix": 0.12 },
    { "type": "rgb_split", "amount": 0.002, "reactive": 1.0 },
    { "type": "bloom", "threshold": 0.65, "intensity": 0.5 }
  ]
}
```

Text placeholders: `{title}`, `{artist}`, `{time}`, `{duration}`.

## 10. Implementation phases

| Phase | Deliverable | Acceptance (human-run for visuals) |
|---|---|---|
| 0. Foundation | package skeleton, config, logging, GL context creation, resize, FPS, clean shutdown | window opens/resizes; no init on import |
| 1. Audio + analysis | decode/load, metadata/cover, playback, pause, seek, volume, FFT bands, beats | audio works, seek accurate, debug bars match synthetic test tone |
| 2. GPU bars | path samplers, instanced bars, four segment styles, gradients, peaks, shake | circle/line/polygon/letter paths look correct at any size |
| 3. Scene | cover disc, fallback art, palette backdrop, text, particles | full visual scene follows track, cover fallback looks intentional |
| 4. Effects | FBO chain, bloom, blur, motion blur, RGB split, mirror, color/vignette | effects toggle live without flicker; 60 fps target |
| 5. Player UI | transport, seek/volume, settings, playlist, drag-drop, shortcuts, persistence | usable with mouse and keyboard; start screen with no track |
| 6. Polish | five presets, README, tests, profiling, licenses | fresh setup runs with documented commands |

Stretch after v1: subset Avee `visualizer_*.json` importer, extra effects (kaleidoscope, zoom blur, godrays), video export, preset editor.

## 11. Headless validation strategy (agent-safe)

Allowed during agent work:

```powershell
$env:SDL_VIDEODRIVER = "dummy"
$env:SDL_AUDIODRIVER = "dummy"
$env:PYGAME_HIDE_SUPPORT_PROMPT = "1"
python -m compileall main.py avee
python -m pytest tests
python -c "import avee.app, avee.audio.analyzer, avee.gfx.paths"
```

Forbidden during agent work:

```text
python main.py
any pygame.display.* / pygame.mixer.* initialization
any GL context creation
any file dialog opening
```

Architecture requirements that make this enforceable:

- `main.py` guards all app startup behind `if __name__ == "__main__"` and `run()`.
- `avee.app` exposes `run()`; importing it has no side effects.
- `app.run()` calls `pygame.init()`, `display.set_mode()`, and `mixer.init()` only after argument validation.
- `AudioEngine` and `Renderer` are constructed only inside `run()`.
- Pure modules (`analyzer`, `paths`, `preset`, `clock`, `colors`, `mathx`) never import pygame mixer/display or call GL.
- Tests use synthetic WAV data generated with `wave` + numpy; no audio device.
- Visual/UI verification is manual by a human, not part of automated checks.

## 12. Testing and performance

- Unit tests: analyzer (sine peaks, beat impulses), path sampling counts/geometry, preset validation/defaults, seek clock math, color conversions.
- Manual QA checklist in README: load each format, seek during playback/pause, resize, fullscreen, all effects, each preset, missing cover, missing metadata.
- Performance target: 60 fps at 1080p on Intel UHD 630; render scale and effect quality configurable; half-res effect targets; persistent VBOs with orphan/subdata; texture and font caches; no per-frame allocations of large surfaces.
- Error handling: clear GL info/error log, warning once when analysis decode is unavailable, non-fatal metadata failures.

## 13. Risks and mitigations

| Risk | Mitigation |
|---|---|
| GL 3.3 core unavailable on a driver | print vendor/version; clear error; attempt compatibility profile; document requirement |
| Audio/visual drift | monotonic clock + channel position reconciliation + configurable offset |
| Seek unsupported by mixer formats | preloaded PCM slicing rather than `music.set_pos` |
| Window/audio opened accidentally by an agent | lazy init + import-safe modules + dummy SDL env + headless-only test policy |
| Fullscreen breaks GL context | borderless desktop-sized window instead of mode switch |
| Missing optional deps | generated cover, filename metadata, pygame PCM fallback |
| UI scope creep | minimal widget set first; settings/playlist after core visualizer |
| Font licensing | copy fonts with their license notices from reference assets |

## 14. Decisions to confirm

1. Presets: ship built-in JSON looks only in v1; Avee JSON importer as stretch.
2. Audio: pure pygame preloaded-PCM playback; no `sounddevice` dependency.
3. Legacy: keep `main_program.py` untouched until parity, then move to `legacy/`.
4. UI: full transport + settings + playlist, not only visualizer toggles.
5. Agent policy: no pygame window, GL context, audio device, or dialogs during any automated work.
