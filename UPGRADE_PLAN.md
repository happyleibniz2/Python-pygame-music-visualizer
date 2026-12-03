# Visualizer Upgrade Plan

This is an incremental plan for the existing Avee Py player. The original architecture and headless policy in `plan.md` remain authoritative.

## Hard boundaries

- No pygame window, OpenGL context, audio device, sound, screenshot, or native dialog during implementation or verification.
- Use synthetic numpy audio, pure state tests, mocked GL objects, shader-source checks, imports, and compilation only.
- Keep dependencies unchanged and preserve every existing preset through normalization defaults.
- Platform capture, MIDI/OSC, wallpaper integration, and video export are deferred: they need platform APIs or external encoders and cannot be verified responsibly in this environment.

## Milestones

- [ ] **Audio intelligence:** stereo waveforms/balance/width, bounded adaptive spectral gain, separate bass/mid/treble onsets, tempo and four-beat phase tracking.
- [ ] **Musical direction:** calm/build/peak section detection, drop accents, beat-aware camera motion, and an optional timed preset rotator that pauses with playback and while settings are open.
- [ ] **New scene renderers:** independent left/right oscilloscopes with glow, plus a perspective spectrum-history terrain with aspect-correct geometry.
- [ ] **Finishing and streaming:** kaleidoscope and CRT post-effects, an exact solid chroma-key background mode, and runtime controls.
- [ ] **Control surface:** an Audio settings tab for sensitivity, smoothing, dynamic range, visual sync, preset rotation, chroma key, and live tempo/section telemetry.
- [ ] **Showcase and verification:** add a Stereo Terrain preset, update documentation, validate all shipped presets and shaders, and run the complete silent test suite.

## Acceptance criteria

- Synthetic stereo signals produce independent channel data and bounded stereo metrics.
- Beat impulse trains produce plausible tempo/phase state; onset bands and adaptive gain stay finite and bounded.
- Terrain/waveform geometry is finite, aspect-correct, and responds to spectrum/waveform input.
- Existing JSON presets normalize with new effects disabled; the new preset validates without GL.
- No test constructs `AveeApp`, initializes pygame, creates a window/context, or opens audio.
