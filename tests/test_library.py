from __future__ import annotations

from avee.audio.library import Playlist, is_audio_file, scan_folder


def test_playlist_filter_next_previous_and_repeat():
    playlist = Playlist()
    playlist.set_files(["a.mp3", "notes.txt", "b.ogg", "c.wav"])
    assert len(playlist) == 3
    assert playlist.current == "a.mp3"
    assert playlist.next() == "b.ogg"
    assert playlist.previous() == "a.mp3"
    playlist.repeat = "off"
    playlist.play_index(2)
    assert playlist.next(automatic=True) is None
    assert playlist.next(automatic=False) == "a.mp3"
    playlist.repeat = "one"
    playlist.play_index(1)
    assert playlist.next(automatic=True) == "b.ogg"
    playlist.repeat = "all"
    playlist.play_index(2)
    assert playlist.next(automatic=True) == "a.mp3"


def test_shuffle_never_immediately_repeats():
    playlist = Playlist()
    playlist.set_files(["a.mp3", "b.mp3", "c.mp3"])
    playlist.shuffle = True
    for _ in range(20):
        previous = playlist.index
        assert playlist.next() is not None
        assert playlist.index != previous


def test_folder_scan_is_sorted_and_optional_recursive(tmp_path):
    (tmp_path / "b.MP3").write_bytes(b"")
    (tmp_path / "a.wav").write_bytes(b"")
    (tmp_path / "ignore.txt").write_text("x", encoding="utf-8")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "c.ogg").write_bytes(b"")
    assert [path.rsplit("\\", 1)[-1].rsplit("/", 1)[-1] for path in scan_folder(tmp_path)] == ["a.wav", "b.MP3"]
    assert len(scan_folder(tmp_path, recursive=True)) == 3
    assert is_audio_file("track.flac")
    assert not is_audio_file("cover.jpg")
