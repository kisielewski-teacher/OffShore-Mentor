import math
import re

import numpy as np
from hypothesis import given
from hypothesis import strategies as st

from planner.formatting import VEGA_LOCALE, pl_cell, pl_g, pl_number

NBSP = "\u00a0"


def test_thousands_get_a_non_breaking_space_and_decimals_a_comma():
    assert pl_number(1318000) == f"1{NBSP}318{NBSP}000"
    assert pl_number(1234.567, 2) == f"1{NBSP}234,57"
    assert pl_number(-5200) == f"-5{NBSP}200"
    assert pl_number(5200, signed=True) == f"+5{NBSP}200"
    assert pl_number(0, signed=True) == "+0"


def test_rounding_to_zero_never_shows_a_minus():
    assert pl_number(-0.2) == "0"
    assert pl_number(-0.001, 2) == "0,00"


@given(st.floats(-1e12, 1e12), st.integers(0, 3))
def test_formatted_number_reads_back_as_the_rounded_value(value, decimals):
    text = pl_number(value, decimals)
    assert "." not in text
    assert math.isclose(float(text.replace(NBSP, "").replace(",", ".")), round(value, decimals), abs_tol=1e-6)


def test_short_form_keeps_only_needed_decimals():
    assert [pl_g(v) for v in (1.5, 15.0, 0.1 * 3)] == ["1,5", "15", "0,3"]


def test_short_form_accepts_its_own_output():
    # AppTest w Streamlit 1.54 podaje format_func suwaka już sformatowany napis
    assert pl_g(pl_g(1.5)) == "1,5"


def test_table_cells():
    assert pl_cell(np.float64(120.0)) == "120"
    assert pl_cell(np.float64(12.3456)) == "12,35"
    assert pl_cell(np.int64(45000)) == f"45{NBSP}000"
    assert pl_cell(float("nan")) == "" and pl_cell(None) == ""
    assert pl_cell("T-01") == "T-01"
    assert pl_cell(True) is True


def test_chart_locale_uses_the_same_separators():
    assert VEGA_LOCALE["decimal"] == "," and VEGA_LOCALE["thousands"] == NBSP


# zapis angielski: 1,318,000 albo 1.5 (ale nie numeracja „14.4” w nagłówkach)
ENGLISH = re.compile(r"\d,\d{3}(?!\d)|\d\.\d")


def test_app_shows_no_english_number_format():
    from streamlit.testing.v1 import AppTest

    from tests.test_app_smoke import APP_PATH

    at = AppTest.from_file(APP_PATH, default_timeout=120).run()
    at.select_slider[0].set_value(1.4)
    next(b for b in at.button if b.label == "Start symulacji").click().run()
    at.button(key="solve_optimal_btn").click().run()
    at.button(key="roll_run_btn").click().run()
    for key in ("mentor_check", "task_check"):
        at.button(key=key).click().run()
    assert not at.exception
    texts = [e.value for kind in (at.markdown, at.caption, at.info, at.success, at.warning) for e in kind]
    texts += [f"{m.label} {m.value} {m.delta}" for m in at.metric]
    texts += [s.label for s in at.radio]
    # liczą się tylko treści widoczne: bez arkusza stylów i atrybutów znaczników
    visible = [re.sub(r"(?s)<(style|script)>.*?</\1>|<[^>]+>", "", t) for t in texts]
    # „Apache-2.0” to nazwa licencji (podpis modelu Bielik), nie liczba
    bad = [t for t in visible if ENGLISH.search(t.replace("Apache-2.0", ""))]
    assert not bad


def test_tables_have_polish_column_names():
    from streamlit.testing.v1 import AppTest

    from planner.formatting import COLUMN_LABELS
    from planner.simulate import _SCHEDULE_COLUMNS
    from tests.test_app_smoke import APP_PATH

    at = AppTest.from_file(APP_PATH, default_timeout=120).run()
    next(b for b in at.button if b.label == "Start symulacji").click().run()
    at.button(key="roll_run_btn").click().run()
    assert not at.exception
    assert set(_SCHEDULE_COLUMNS) | {"note", "power_mw"} <= set(COLUMN_LABELS)
    columns = [str(c) for table in at.dataframe for c in table.value.columns]
    assert "Usterka" in columns and "Dzień" in columns
    assert not [c for c in columns if "_" in c or c in COLUMN_LABELS]
