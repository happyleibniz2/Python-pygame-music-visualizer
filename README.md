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


