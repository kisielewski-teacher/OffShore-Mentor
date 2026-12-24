"""Gdzie aplikacja może zapisywać pliki.

Po instalacji w Program Files zwykły użytkownik nie może pisać obok programu,
więc wtedy logi trafiają do jego własnego folderu (%LOCALAPPDATA%).
"""

import os
import tempfile
from pathlib import Path


def log_path(app_dir, name: str) -> str:
    """Ścieżka pliku logu: w logs/ obok programu, a gdy się nie da, u użytkownika."""
    user = os.environ.get("LOCALAPPDATA") or tempfile.gettempdir()
    for folder in (Path(app_dir) / "logs", Path(user) / "OffShoreMentor" / "logs"):
        path = folder / name
        try:
            folder.mkdir(parents=True, exist_ok=True)
            with open(path, "a", encoding="utf-8"):
                pass
            return str(path)
        except OSError:
            continue
    return str(Path(tempfile.gettempdir()) / name)
