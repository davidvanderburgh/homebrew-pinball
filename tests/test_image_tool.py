"""The image tool: where things are, and what it tells the dev console."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import image  # noqa: E402


def test_a_windows_path_as_the_build_linux_sees_it():
    assert image.linux_path(Path("C:/Users/someone/game/build")) == "/mnt/c/Users/someone/game/build" or sys.platform != "win32"


def test_a_run_whose_program_has_gone_is_not_running(tmp_path, monkeypatch):
    monkeypatch.setattr(image, "BUILD", tmp_path)
    monkeypatch.setattr(image, "STATUS", tmp_path / "image.json")
    monkeypatch.setattr(image, "KEY", tmp_path / "media-key.txt")
    (tmp_path / "image.json").write_text(json.dumps({"state": "running", "pid": 0, "what": "build"}))
    now = image.status()
    assert now["state"] == "failed"
    assert now["file"] == "" and now["key"] is False


def test_no_run_yet(tmp_path, monkeypatch):
    monkeypatch.setattr(image, "BUILD", tmp_path)
    monkeypatch.setattr(image, "STATUS", tmp_path / "image.json")
    assert image.status()["state"] == "none"
