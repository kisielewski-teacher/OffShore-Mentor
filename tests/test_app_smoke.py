"""Testy dymne (smoke tests) całej aplikacji Streamlit.

Uruchamiają streamlit_app.py w symulowanym środowisku Streamlit
(streamlit.testing.v1.AppTest) i sprawdzają, że skrypt wykonuje się
bez wyjątków - zarówno przed, jak i po uruchomieniu symulacji.
"""

from pathlib import Path

from streamlit.testing.v1 import AppTest

APP_PATH = str(Path(__file__).resolve().parents[1] / "streamlit_app.py")


def test_app_loads_without_exceptions_before_simulation():
    at = AppTest.from_file(APP_PATH)
    at.run(timeout=30)
    assert not at.exception


def test_app_runs_simulation_without_exceptions():
    at = AppTest.from_file(APP_PATH)
    at.run(timeout=30)
    assert not at.exception

    start_buttons = [b for b in at.button if b.label == "Start symulacji"]
    assert len(start_buttons) == 1

    start_buttons[0].click().run(timeout=30)
    assert not at.exception

    # KPI metrics should now be present with a schedule computed
    metric_labels = {m.label for m in at.metric}
    assert "Zaplanowane naprawy" in metric_labels
    assert "Niezaplanowane" in metric_labels
    assert "Szac. koszt [PLN]" in metric_labels


def test_app_simulation_survives_a_second_rerun():
    # Re-running the script (e.g. via a widget interaction) should keep
    # using the cached sim_data in session_state without re-raising.
    at = AppTest.from_file(APP_PATH)
    at.run(timeout=30)
    at.button[0].click().run(timeout=30)
    assert not at.exception

    at.run(timeout=30)
    assert not at.exception


def _select_weather(at, label_part):
    box = next(s for s in at.selectbox if s.label == "Pogoda")
    box.set_value(next(o for o in box.options if label_part in o))


def test_app_runs_on_real_weather_single_and_rolling():
    at = AppTest.from_file(APP_PATH)
    at.run(timeout=30)
    _select_weather(at, "Lipiec")
    at.run(timeout=30)
    next(b for b in at.button if b.label == "Start symulacji").click().run(timeout=60)
    assert not at.exception
    assert "Utracona energia [MWh]" in {m.label for m in at.metric}

    next(b for b in at.button if b.label == "Uruchom symulację wielodniową").click().run(timeout=90)
    assert not at.exception
    assert at.session_state["rolling_mwh"] >= 0


def test_app_survives_real_weather_with_no_good_windows():
    # bardzo ostre progi + zimowy miesiąc = brak okien; aplikacja ma się nie wywrócić
    at = AppTest.from_file(APP_PATH)
    at.run(timeout=30)
    _select_weather(at, "Styczeń")
    next(s for s in at.slider if s.label == "Próg Hs [m]").set_value(0.5)
    next(s for s in at.slider if s.label == "Próg wiatru [m/s]").set_value(5.0)
    at.run(timeout=30)
    next(b for b in at.button if b.label == "Start symulacji").click().run(timeout=60)
    assert not at.exception
    assert next(m for m in at.metric if m.label == "Zaplanowane naprawy").value == "0"
