"""Program zainstalowany w Program Files: obok plików nie wolno pisać."""

from pathlib import Path

from planner.paths import log_path


def test_log_stays_next_to_the_app_when_writable(tmp_path):
    assert Path(log_path(tmp_path, "a.log")) == tmp_path / "logs" / "a.log"


def test_log_moves_to_user_folder_when_app_folder_is_read_only(tmp_path, monkeypatch):
    app = tmp_path / "app"
    app.mkdir()
    (app / "logs").write_text("plik zamiast katalogu: tu nie da się pisać")
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "user"))

    path = Path(log_path(app, "a.log"))

    assert path == tmp_path / "user" / "OffShoreMentor" / "logs" / "a.log"
    assert path.parent.is_dir()


def test_log_moves_when_the_existing_file_cannot_be_opened(tmp_path, monkeypatch):
    app = tmp_path / "app"
    (app / "logs" / "a.log").mkdir(parents=True)  # nie da się otworzyć do dopisywania
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "user"))

    assert Path(log_path(app, "a.log")).is_relative_to(tmp_path / "user")
