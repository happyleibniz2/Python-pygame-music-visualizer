"""Track tags and embedded cover art (optional mutagen dependency)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from avee.util.logging import get_logger

log = get_logger("metadata")


@dataclass(slots=True)
class TrackInfo:
    path: str
    title: str
    artist: str
    album: str = ""
    duration: float = 0.0
    cover_bytes: bytes | None = None
    cover_mime: str = "image/jpeg"


def _first(value, default: str = "") -> str:
    if value is None:
        return default
    if isinstance(value, (list, tuple)):
        return str(value[0]) if value else default
    return str(value)


def read_metadata(path: str | Path, duration: float = 0.0) -> TrackInfo:
    path = str(path)
    fallback_title = Path(path).stem or "Unknown track"
    info = TrackInfo(path=path, title=fallback_title, artist="Unknown Artist", duration=duration)
    try:
        from mutagen import File as MutagenFile
    except ImportError:
        return info

    try:
        audio = MutagenFile(path)
    except Exception as exc:  # mutagen raises many format-specific errors
        log.debug("Metadata read failed for %s: %s", path, exc)
        return info
    if audio is None:
        return info

    try:
        if getattr(audio, "info", None) is not None and not duration:
            info.duration = float(getattr(audio.info, "length", 0.0) or 0.0)
    except (TypeError, ValueError):
        pass

    try:
        suffix = Path(path).suffix.lower()
        if suffix == ".mp3":
            from mutagen.id3 import ID3

            tags = ID3(path)
            info.title = _first(tags.get("TIT2"), info.title)
            info.artist = _first(tags.get("TPE1"), info.artist)
            info.album = _first(tags.get("TALB"), "")
            for tag in tags.values():
                if tag.__class__.__name__ == "APIC":
                    info.cover_bytes = bytes(tag.data)
                    info.cover_mime = str(getattr(tag, "mime", "image/jpeg"))
                    break
        elif suffix == ".flac":
            from mutagen.flac import FLAC

            flac = FLAC(path)
            info.title = _first(flac.get("title"), info.title)
            info.artist = _first(flac.get("artist"), info.artist)
            info.album = _first(flac.get("album"), "")
            if flac.pictures:
                info.cover_bytes = bytes(flac.pictures[0].data)
                info.cover_mime = str(flac.pictures[0].mime or "image/jpeg")
        elif suffix in {".m4a", ".mp4", ".aac"}:
            from mutagen.mp4 import MP4

            mp4 = MP4(path)
            info.title = _first(mp4.get("\xa9nam"), info.title)
            info.artist = _first(mp4.get("\xa9ART"), info.artist)
            info.album = _first(mp4.get("\xa9alb"), "")
            covers = mp4.get("covr")
            if covers:
                info.cover_bytes = bytes(covers[0])
        else:
            tags = getattr(audio, "tags", None)
            if tags:
                info.title = _first(tags.get("title"), info.title)
                info.artist = _first(tags.get("artist"), info.artist)
                info.album = _first(tags.get("album"), "")
    except Exception as exc:
        log.debug("Tag parsing failed for %s: %s", path, exc)

    info.title = info.title.strip() or fallback_title
    info.artist = info.artist.strip() or "Unknown Artist"
    return info


def load_cover_surface(cover_bytes: bytes | None):
    """Decode cover bytes into a pygame.Surface. Caller must be running the app."""
    if not cover_bytes:
        return None
    import io

    import pygame

    try:
        return pygame.image.load(io.BytesIO(cover_bytes))
    except (pygame.error, ValueError, OSError) as exc:
        log.debug("Cover decode failed: %s", exc)
        return None
