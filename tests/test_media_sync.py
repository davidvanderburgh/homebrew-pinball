"""The media sync fetches only what changed and removes what David took out."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools" / "install"))
import media_sync  # noqa: E402


def test_only_new_changed_and_missing_files_are_fetched(tmp_path):
    (tmp_path / "jetsons").mkdir()
    (tmp_path / "jetsons" / "same.ogg").write_bytes(b"x")
    (tmp_path / "jetsons" / "changed.ogg").write_bytes(b"x")
    want = {"jetsons/same.ogg": "a1", "jetsons/changed.ogg": "b2", "jetsons/new.ogg": "c3", "jetsons/lost.ogg": "d4"}
    got = {"jetsons/same.ogg": "a1", "jetsons/changed.ogg": "old", "jetsons/lost.ogg": "d4", "jetsons/gone.ogg": "e5"}
    todo, gone = media_sync.plan(want, got, tmp_path)
    assert todo == ["jetsons/changed.ogg", "jetsons/lost.ogg", "jetsons/new.ogg"]
    assert gone == ["jetsons/gone.ogg"]


def test_the_list_reads_what_windows_wrote(tmp_path):
    path = tmp_path / "media-files.txt"
    path.write_bytes(b"\xef\xbb\xbfa1\tjetsons/clips/a b.ogv\r\nb2\tjetsons/sounds/c.ogg\r\n")
    assert media_sync.read_list(path) == {"jetsons/clips/a b.ogv": "a1", "jetsons/sounds/c.ogg": "b2"}


def test_no_key_means_no_request(tmp_path):
    assert media_sync.sync(tmp_path, tmp_path, "jetsons", "nobody/nothing") is False
