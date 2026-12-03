"""Avee Py command-line entry point.

Importing this file never opens a window or audio device. Only executing it as a
program (without --self-test) enters the human-run graphical application.
"""

from __future__ import annotations

import argparse
import sys


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Avee Py — pygame + OpenGL music visualizer")
    parser.add_argument("files", nargs="*", help="Audio files or folders to add (loaded paused)")
    parser.add_argument("--preset", help="Built-in preset name or JSON path")
    parser.add_argument("--width", type=int, help="Window width (default: half the desktop width)")
    parser.add_argument("--height", type=int, help="Window height (default: half the desktop height)")
    parser.add_argument("--render-scale", type=float, choices=(0.5, 0.75, 1.0, 1.25), help="Internal render scale")
    parser.add_argument("--volume", type=float, help="Initial volume, 0..1")
    parser.add_argument("--fps-cap", type=int, choices=(0, 60, 120), help="Frame cap; 0 is unlimited")
    parser.add_argument("--fullscreen", action="store_true", help="Start borderless fullscreen")
    parser.add_argument("--no-vsync", action="store_true", help="Disable vertical sync")
    parser.add_argument("--debug", action="store_true", help="Verbose logging")
    parser.add_argument("--self-test", action="store_true", help="Run silent, headless logic checks; no window/audio")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    from avee.util.logging import setup_logging

    setup_logging("DEBUG" if args.debug else "INFO")
    if args.self_test:
        from avee.selftest import run_selftest

        return run_selftest()

    from avee.app import run
    from avee.config import load_settings

    config = load_settings()
    for name in ("width", "height", "render_scale", "volume", "fps_cap"):
        value = getattr(args, name)
        if value is not None:
            setattr(config, name, value)
    if args.width is not None or args.height is not None:
        config.window_initialized = True
    if args.preset:
        config.preset = args.preset
    if args.fullscreen:
        config.fullscreen = True
    if args.no_vsync:
        config.vsync = False
    config.sanitize()
    return run(config, args.files)


if __name__ == "__main__":
    sys.exit(main())
