"""Numer wersji w metadanych .exe, instalatorze i CHANGELOG musi być ten sam."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def test_exe_metadata_and_changelog_match_installer_version():
    version = re.search(r"^AppVersion=(\S+)", _read("packaging/installer.iss"), re.M)[1]
    info = _read("packaging/version_info.txt")
    numbers = tuple(int(part) for part in version.split("."))

    for field in ("filevers", "prodvers"):
        assert f"{field}={(*numbers, 0)}" in info
    for field in ("FileVersion", "ProductVersion"):
        assert f"u'{field}', u'{version}.0'" in info
    released = re.search(r"^## \[(\d+\.\d+\.\d+)\]", _read("CHANGELOG.md"), re.M)[1]
    assert released == version
