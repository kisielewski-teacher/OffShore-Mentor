"""Podręcznik ucznia: rysunki powstają z programu, a PDF nie jest starszy niż to, co opisuje."""

from pathlib import Path

import pytest

from tools.podrecznik_odcisk import fingerprint, stamp_in_pdf, ui_labels

ROOT = Path(__file__).resolve().parents[1]
GENERATOR = (ROOT / "tools" / "podrecznik.py").read_text(encoding="utf-8")


def test_handbook_pdf_matches_the_current_program():
    """Nieudany? Sprawdź tekst podręcznika i uruchom: python tools/podrecznik.py"""
    assert stamp_in_pdf(ROOT / "PODRECZNIK_UCZNIA.pdf") == fingerprint(ROOT)


def test_labels_of_the_interface_are_part_of_the_fingerprint():
    labels = ui_labels('st.button("Start")\nc.slider("Próg", 1, 2)\nst.tabs(["A", "B"])\nlog.info("x")')
    assert labels == ["A", "B", "Próg", "Start"]


def test_handbook_does_not_use_hand_made_pictures():
    assert "docs" not in GENERATOR.split('"""', 2)[2]
    assert not (ROOT / "docs" / "podrecznik").exists()


@pytest.mark.parametrize("name", ["fig_map", "fig_windows", "fig_operation", "fig_backlog", "fig_gantt"])
def test_figure_is_drawn_from_program_data(name):
    pytest.importorskip("reportlab")
    pytest.importorskip("matplotlib")
    from tools import podrecznik

    assert getattr(podrecznik, name)().read(8) == b"\x89PNG\r\n\x1a\n"


def test_comparison_caption_follows_the_bars():
    pytest.importorskip("reportlab")
    pytest.importorskip("matplotlib")
    from tools.podrecznik import comparison_caption

    same_cost = comparison_caption([(12, 1.32, 33.31), (10, 1.32, 30.43)])
    assert "tyle samo, naprawia o 2" in same_cost and "więcej na statki" not in same_cost
    assert "więcej na statki" in comparison_caption([(12, 1.0, 33.0), (10, 1.3, 30.0)])
    assert "o 5 usterek więcej" in comparison_caption([(12, 1.0, 33.0), (7, 1.3, 30.0)])


def test_threshold_sliders_are_part_of_the_fingerprint():
    labels = ui_labels((ROOT / "streamlit_app.py").read_text(encoding="utf-8"))
    assert {"Próg Hs [m]", "Próg wiatru [m/s]"} <= set(labels)
