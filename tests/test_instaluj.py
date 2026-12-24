"""instaluj.bat pobiera ostatnie wydanie (tag vX.Y.Z), a nie gałąź z pracą w toku."""

import re
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = (Path(__file__).resolve().parents[1] / "instaluj.bat").read_text(encoding="utf-8")


def _resolver() -> str:
    """Polecenie PowerShell, którym instalator ustala numer wydania."""
    line = next(row for row in SCRIPT.splitlines() if "/releases/latest" in row and "-Command" in row)
    command = re.search(r'-Command "(.*)" > ', line)[1]
    return command.replace("%REPO%", "wlasciciel/projekt")


def _run(fake_web: str) -> subprocess.CompletedProcess:
    stub = "function Invoke-WebRequest { " + fake_web + " }; "
    return subprocess.run(
        ["powershell", "-NoProfile", "-Command", stub + _resolver()],
        capture_output=True, text=True, timeout=60,
    )


def _redirect_to(url: str) -> str:
    return f"[pscustomobject]@{{BaseResponse=@{{ResponseUri=[uri]'{url}'}}}}"


windows_only = pytest.mark.skipif(shutil.which("powershell") is None, reason="wymaga Windows PowerShell")


def test_downloads_a_tag_never_a_branch():
    assert "/archive/refs/tags/%WERSJA%.zip" in SCRIPT
    assert "refs/heads" not in SCRIPT


@windows_only
def test_resolver_returns_the_tag_of_the_latest_release():
    result = _run(_redirect_to("https://github.com/wlasciciel/projekt/releases/tag/v1.12.3"))

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "v1.12.3"


@windows_only
@pytest.mark.parametrize("url", [
    "https://github.com/wlasciciel/projekt/releases",
    "https://github.com/wlasciciel/projekt/releases/tag/v1.0-instalator",
    "https://github.com/wlasciciel/projekt/releases/tag/v1.2.0-rc1",
    "https://github.com/wlasciciel/projekt/releases/tag/v1.2.0%26calc",
])
def test_resolver_rejects_anything_but_a_version_tag(url):
    result = _run(_redirect_to(url))

    assert result.returncode == 2
    assert result.stdout.strip() == ""


@windows_only
def test_resolver_reports_network_failure():
    result = _run("throw 'brak sieci'")

    assert result.returncode == 1
    assert result.stdout.strip() == ""
