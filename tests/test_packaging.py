"""Paczka .exe: skrypt budowania dołącza to, czego aplikacja potrzebuje, a uruchamiacz nie zapętla się."""

import re
import subprocess
import sys
from pathlib import Path

import pytest

import launcher

ROOT = Path(__file__).resolve().parents[1]
BUILD_PS1 = (ROOT / "packaging" / "build_exe.ps1").read_text(encoding="utf-8")
BUILD_BAT = (ROOT / "packaging" / "build_exe.bat").read_text(encoding="utf-8")


def _args(flag: str) -> set:
    return set(re.findall(rf'"{flag}",\s*"([^"]+)"', BUILD_PS1))


# streamlit_app.py trafia do paczki jako zwykły plik, więc PyInstaller nie widzi jego importów.
@pytest.mark.parametrize("folder", ["assets", "data", "modules", "planner", "viz"])
def test_build_adds_every_folder_the_app_reads(folder):
    assert f"{folder};{folder}" in _args("--add-data")


@pytest.mark.parametrize("package", ["streamlit", "altair", "pydeck", "pulp", "pandas"])
def test_build_collects_libraries_imported_by_the_app(package):
    assert package in _args("--collect-all") | _args("--hidden-import")


def test_build_keeps_streamlit_metadata_and_web_files():
    assert "streamlit" in _args("--collect-all")
    assert "streamlit" in _args("--copy-metadata")


@pytest.mark.parametrize("package", ["planner", "modules", "viz"])
def test_build_follows_imports_of_local_modules(package):
    assert package in _args("--collect-submodules")


def test_batch_wrapper_keeps_the_launcher_as_entry_point():
    assert "streamlit_app.py" not in BUILD_BAT
    assert "build_exe.ps1" in BUILD_BAT


def _fake_streamlit(monkeypatch, tmp_path, main):
    from streamlit.web import cli

    monkeypatch.setattr(launcher, "_base_dir", lambda: str(tmp_path))
    monkeypatch.setattr(cli, "main", main)
    monkeypatch.setattr(sys, "argv", ["launcher.py"])


def test_failed_start_shows_one_error_and_never_respawns(monkeypatch, tmp_path):
    """W paczce sys.executable to sam .exe: ponowne uruchomienie go daje nieskończoną pętlę."""
    spawned, dialogs = [], []

    def broken():
        raise RuntimeError("nie wystartował")

    _fake_streamlit(monkeypatch, tmp_path, broken)
    for name in ("Popen", "run", "call", "check_call"):
        monkeypatch.setattr(subprocess, name, lambda *a, **k: spawned.append(a))
    monkeypatch.setattr(launcher, "_show_error_dialog", lambda *a: dialogs.append(a))

    with pytest.raises(SystemExit) as stopped:
        launcher.main()

    assert stopped.value.code == 1
    assert spawned == []
    assert len(dialogs) == 1


def test_start_opens_the_browser_without_asking_questions(monkeypatch, tmp_path):
    """Paczka nie ma konsoli: bez otwartej przeglądarki użytkownik nic nie zobaczy."""
    seen = []
    _fake_streamlit(monkeypatch, tmp_path, lambda: seen.extend(sys.argv) or 0)

    with pytest.raises(SystemExit):
        launcher.main()

    options = dict(zip(seen[3::2], seen[4::2]))
    assert options["--server.headless"] == "false"
    assert options["--server.showEmailPrompt"] == "false"
    assert options["--global.developmentMode"] == "false"
    assert options["--client.toolbarMode"] == "viewer"  # bez przycisku „Deploy”


def test_build_adds_the_streamlit_config():
    """Bez niego paczka nie ma motywu i wysyła statystyki użycia (domyślnie włączone)."""
    assert ".streamlit/config.toml;.streamlit" in _args("--add-data")


def test_build_lets_pyinstaller_import_the_local_modules():
    """--collect-submodules szuka pakietów w osobnym procesie; bez PYTHONPATH po cichu nie zbiera nic."""
    assert re.search(r"^\$env:PYTHONPATH = \(Get-Location\)\.Path", BUILD_PS1, re.M)


def test_build_ships_a_ready_icon_atlas():
    """W Program Files aplikacja nie dopisze static/icons.png po instalacji."""
    assert "static;static" in _args("--add-data")
    assert BUILD_PS1.index("import modules.visual") < BUILD_PS1.index("pyinstaller @pyinstallerArgs")


def test_spec_file_is_generated_by_the_build_and_not_kept_in_the_repository():
    """build_exe.ps1 nadpisuje OffShoreMentor.spec, więc kopia w repozytorium tylko myli."""
    tracked = subprocess.check_output(["git", "ls-files", "*.spec"], cwd=ROOT, text=True)
    assert tracked == ""
    assert "*.spec" in (ROOT / ".gitignore").read_text(encoding="utf-8").split()
