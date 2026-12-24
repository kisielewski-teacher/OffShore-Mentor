"""Odcisk tego, co opisuje podręcznik. Zapisany w PDF pozwala wykryć, że jest nieaktualny.

Tylko biblioteka standardowa: test działa także tam, gdzie nie ma reportlab.
"""

import ast
import hashlib
import re
from pathlib import Path

# pliki, z których biorą się treść, liczby i rysunki
SOURCES = ("tools/podrecznik.py", "planner/mentor.py", "planner/plan.py",
           "planner/simulate.py", "planner/optimizer.py")
_WIDGETS = {"button", "slider", "select_slider", "selectbox", "tabs", "checkbox", "toggle", "radio", "number_input",
            "text_input", "form_submit_button", "metric", "header", "subheader", "expander"}


def ui_labels(code: str) -> list[str]:
    """Napisy na przyciskach, suwakach, zakładkach i nagłówkach aplikacji."""
    labels = []
    for node in ast.walk(ast.parse(code)):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and node.func.attr in _WIDGETS and node.args):
            continue
        for part in ast.walk(node.args[0]):
            if isinstance(part, ast.Constant) and isinstance(part.value, str):
                labels.append(part.value)
    return sorted(labels)


def fingerprint(root: Path) -> str:
    digest = hashlib.sha256()
    for name in SOURCES:
        digest.update((root / name).read_text(encoding="utf-8").encode("utf-8"))
    for label in ui_labels((root / "streamlit_app.py").read_text(encoding="utf-8")):
        digest.update(label.encode("utf-8") + b"\0")
    return digest.hexdigest()[:16]


def stamp_in_pdf(pdf: Path) -> str | None:
    found = re.search(rb"odcisk-([0-9a-f]{16})", pdf.read_bytes())
    return found.group(1).decode() if found else None
