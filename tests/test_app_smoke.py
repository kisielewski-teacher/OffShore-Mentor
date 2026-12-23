"""Testy dymne (smoke tests) całej aplikacji Streamlit.

Uruchamiają streamlit_app.py w symulowanym środowisku Streamlit
(streamlit.testing.v1.AppTest) i sprawdzają, że skrypt wykonuje się
bez wyjątków - zarówno przed, jak i po uruchomieniu symulacji.
"""

import json
from pathlib import Path
from types import SimpleNamespace

import streamlit as st
from streamlit.testing.v1 import AppTest

from modules import visual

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
    next(s for s in at.select_slider if s.label == "Próg Hs [m]").set_value(0.5)
    next(s for s in at.select_slider if s.label == "Próg wiatru [m/s]").set_value(5.0)
    at.run(timeout=30)
    next(b for b in at.button if b.label == "Start symulacji").click().run(timeout=60)
    assert not at.exception
    assert next(m for m in at.metric if m.label == "Zaplanowane naprawy").value == "0"


def test_mentor_tab_before_and_after_simulation():
    at = AppTest.from_file(APP_PATH)
    at.run(timeout=30)
    assert not at.exception
    assert any("Najpierw uruchom" in i.value for i in at.info)

    # przy domyślnych 30 usterkach flota zdąża ze wszystkim; diagnoza wymaga przeciążenia
    next(s for s in at.slider if s.label == "Liczba usterek").set_value(80)
    at.run(timeout=30)
    next(b for b in at.button if b.label == "Start symulacji").click().run(timeout=60)
    assert not at.exception
    assert any("Niezaplanowane:" in m.value for m in at.markdown)

    for key in ("loose_hs", "strict_hs", "loose_wind", "extra_vessel"):
        next(s for s in at.selectbox if s.key == "mentor_exp").set_value(key)
        next(r for r in at.radio if r.key == "mentor_guess").set_value("Wzrośnie")
        next(b for b in at.button if b.key == "mentor_check").click().run(timeout=60)
        assert not at.exception
        assert at.session_state["mentor_result"][0] == key


def test_mentor_with_no_unplanned_faults_shows_success():
    at = AppTest.from_file(APP_PATH)
    at.run(timeout=30)
    next(s for s in at.slider if s.label == "Liczba usterek").set_value(10)
    next(s for s in at.select_slider if s.label == "Próg Hs [m]").set_value(3.0)
    next(s for s in at.select_slider if s.label == "Próg wiatru [m/s]").set_value(20.0)
    at.run(timeout=30)
    next(b for b in at.button if b.label == "Start symulacji").click().run(timeout=60)
    assert not at.exception
    assert next(m for m in at.metric if m.label == "Niezaplanowane").value == "0"
    assert any("Wszystkie usterki zostały zaplanowane" in x.value for x in at.success)


def test_mentor_ai_section_is_safe_without_credentials(monkeypatch):
    # bez klucza i z nieosiągalnym adresem: przycisk nie może wywrócić aplikacji ani wyjść do sieci
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "http://127.0.0.1:9")
    monkeypatch.delenv("HF_TOKEN", raising=False)
    monkeypatch.delenv("HUGGING_FACE_HUB_TOKEN", raising=False)
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://127.0.0.1:9")  # brak lokalnej Ollamy
    monkeypatch.delenv("AI_PROVIDER", raising=False)
    at = AppTest.from_file(APP_PATH)
    at.run(timeout=30)
    next(b for b in at.button if b.label == "Start symulacji").click().run(timeout=60)
    assert not at.exception
    ask = [b for b in at.button if b.key == "ai_ask"]
    if not ask:  # brak dostawcy: sekcja mówi, gdzie mentor AI działa
        assert any("w wersji zainstalowanej na komputerze" in c.value for c in at.caption)
        return
    next(t for t in at.text_input if t.key == "ai_question").set_value("Dlaczego?")
    ask[0].click().run(timeout=60)
    assert not at.exception
    assert at.session_state["ai_answer"]


def _metric(at, label):
    return next(m for m in at.metric if m.label == label).value


def test_energy_price_changes_money_but_not_energy():
    at = AppTest.from_file(APP_PATH)
    at.run(timeout=30)
    next(b for b in at.button if b.label == "Start symulacji").click().run(timeout=60)
    mwh, pln = _metric(at, "Utracona energia [MWh]"), _metric(at, "Strata energii [PLN]")

    next(s for s in at.slider if s.label == "Cena energii [PLN/MWh]").set_value(1000)
    at.run(timeout=60)
    assert not at.exception
    assert _metric(at, "Utracona energia [MWh]") == mwh
    assert _metric(at, "Strata energii [PLN]") != pln


def test_optimal_comparison_shows_energy_and_is_cleared_by_new_simulation():
    at = AppTest.from_file(APP_PATH)
    at.run(timeout=30)
    next(s for s in at.slider if s.label == "Liczba usterek").set_value(10)
    at.run(timeout=30)
    next(b for b in at.button if b.label == "Start symulacji").click().run(timeout=60)
    next(b for b in at.button if b.key == "solve_optimal_btn").click().run(timeout=90)
    assert not at.exception
    labels = {m.label for m in at.metric}
    assert {"Strata energii (optymalny)", "Koszt + strata (optymalny)"} <= labels

    next(b for b in at.button if b.label == "Start symulacji").click().run(timeout=60)
    assert "Strata energii (optymalny)" not in {m.label for m in at.metric}


def test_default_scenario_has_something_to_diagnose_and_allows_solver():
    at = AppTest.from_file(APP_PATH)
    at.run(timeout=30)
    assert next(s for s in at.slider if s.label == "Liczba usterek").value == 40
    next(b for b in at.button if b.label == "Start symulacji").click().run(timeout=60)
    assert int(_metric(at, "Niezaplanowane")) > 0
    assert not next(b for b in at.button if b.key == "solve_optimal_btn").disabled


def test_comparison_shows_no_arrow_when_nothing_changes():
    at = AppTest.from_file(APP_PATH)
    at.run(timeout=30)
    next(s for s in at.slider if s.label == "Liczba usterek").set_value(10)
    next(b for b in at.button if b.label == "Start symulacji").click().run(timeout=60)
    next(b for b in at.button if b.key == "solve_optimal_btn").click().run(timeout=60)
    deltas = {m.label: m.delta for m in at.metric if "optymalny" in m.label}
    assert deltas
    assert not [d for d in deltas.values() if d.split()[:1] in (["0"], ["-0"])], deltas


def test_mentor_fleet_task_and_quiz_work_without_a_simulation():
    at = AppTest.from_file(APP_PATH)
    at.run(timeout=30)
    at.radio(key="task_fleet_0").set_value(2)
    at.radio(key="task_fleet_1").set_value(2)
    at.radio(key="task_fleet_2").set_value(0)
    at.button(key="task_check").click().run(timeout=60)
    assert any("Zadanie zaliczone" in s.value for s in at.success)
    at.radio(key="quiz_0").set_value(at.radio(key="quiz_0").options[0])
    at.button(key="quiz_check").click().run(timeout=60)
    assert not at.exception
    assert any("Wynik quizu" in m.value for m in at.markdown)


def test_mentor_texts_are_readable_without_seeing_icons_or_layout():
    at = AppTest.from_file(APP_PATH, default_timeout=60).run()
    at.button(key="task_check").click().run()
    at.button(key="quiz_check").click().run()
    assert not at.exception
    texts = [m.value for m in at.markdown]
    assert any(t.startswith("❌ Niespełnione:") for t in texts)
    assert any(t.startswith("✅ Spełnione:") for t in texts)
    assert "Pytanie 2: brak odpowiedzi." in [i.value for i in at.info]
    rent = next(m for m in at.metric if m.label == "Koszt statków [PLN]")
    assert rent.value == "1\u00a0318\u00a0000"


def test_map_radius_units_reach_the_browser_as_text():
    """pydeck zamienia zwykły napis na wyrażenie "@@=pixels"; nowy Streamlit zalewa wtedy mapę kolorem."""
    at = AppTest.from_file(APP_PATH)
    at.run(timeout=30)
    at.button[0].click().run(timeout=30)

    maps = at.get("deck_gl_json_chart")
    assert maps
    for chart in maps:
        assert '"@@=pixels"' not in chart.proto.json
        assert '"radiusUnits"' in chart.proto.json


def test_animation_map_has_no_radius_units_as_expression():
    source = (Path(APP_PATH).parent / "modules" / "visual.py").read_text(encoding="utf-8")
    assert 'radius_units="pixels"' not in source


def test_every_chart_carries_the_polish_number_format():
    """Streamlit >= 1.60 wycina formatLocale z usermeta, więc format musi być w samej specyfikacji."""
    at = AppTest.from_file(APP_PATH)
    at.run(timeout=30)
    at.button[0].click().run(timeout=30)
    [b for b in at.button if b.label == "Uruchom symulację wielodniową"][0].click().run(timeout=60)

    charts = at.get("arrow_vega_lite_chart") or at.get("vega_lite_chart")
    assert len(charts) >= 5
    for chart in charts:
        number = json.loads(chart.proto.spec)["config"]["locale"]["number"]
        assert number["decimal"] == ","


def test_static_map_shows_the_port_and_readable_icons():
    at = AppTest.from_file(APP_PATH)
    at.run(timeout=30)
    at.button[0].click().run(timeout=30)

    spec = json.loads(at.get("deck_gl_json_chart")[0].proto.json)
    view = spec["initialViewState"]
    assert view["latitude"] < 54.9 and view["zoom"] < 9  # kadr sięga na południe, do Ustki
    sizes = [layer["getSize"] for layer in spec["layers"] if layer["@@type"] == "IconLayer"]
    assert len(sizes) == 2 and min(sizes) >= 34


def test_vessel_animation_draws_a_frame(monkeypatch):
    def stop_after_first_frame(_):
        st.session_state.anim["running"] = False

    monkeypatch.setattr(visual, "time", SimpleNamespace(sleep=stop_after_first_frame))
    at = AppTest.from_file(APP_PATH)
    at.run(timeout=30)
    at.button[0].click().run(timeout=30)
    [b for b in at.button if b.label == "▶️ Start animacji"][0].click().run(timeout=60)

    assert not at.exception
    view = json.loads(at.get("deck_gl_json_chart")[-1].proto.json)["initialViewState"]
    assert view["latitude"] < 54.9  # port w kadrze
