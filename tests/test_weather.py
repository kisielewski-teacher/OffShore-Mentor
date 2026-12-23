"""Testy scenariusza na realnych danych pogodowych."""

import pandas as pd
import pytest

from planner.plan import HUB_WIND_FACTOR, Window, feasible, gen_faults, gen_vessels, plan_repairs
from planner.weather import (
    available_scenarios,
    load_weather,
    wind_from_weather,
    windows_from_weather,
)
from tests._helpers import assert_schedule_invariants
from viz.weather_chart import weather_charts


def _df(hs, ws):
    n = len(hs)
    return pd.DataFrame(
        {"time": pd.date_range("2024-01-01", periods=n, freq="h"), "hs_m": hs, "wind_ms": ws}
    )


def test_data_file_loads_and_is_sane():
    df = load_weather()
    assert len(df) >= 8760
    assert df["hs_m"].between(0, 15).all() and df["wind_ms"].between(0, 60).all()
    assert df["time"].is_monotonic_increasing


def test_runs_of_good_hours_become_windows_with_max_values():
    df = _df([0.5, 0.6, 3.0, 0.4, 0.4], [5, 7, 5, 4, 9])
    ws = windows_from_weather(df, 0, 1, hs_thr=1.5, wind_thr=15.0)
    assert [(w.start, w.end) for w in ws] == [(0, 2), (3, 5)]
    assert (ws[0].hs_m, ws[0].wind_ms) == (0.6, 7)
    assert (ws[1].hs_m, ws[1].wind_ms) == (0.4, 9)


def test_wind_above_threshold_splits_window():
    df = _df([0.5] * 4, [5, 20, 5, 5])
    ws = windows_from_weather(df, 0, 1, hs_thr=1.5, wind_thr=15.0)
    assert [(w.start, w.end) for w in ws] == [(0, 1), (2, 4)]


def test_missing_values_are_unsafe():
    df = _df([0.5, float("nan"), 0.5], [5, 5, float("nan")])
    ws = windows_from_weather(df, 0, 1, hs_thr=1.5, wind_thr=15.0)
    assert [(w.start, w.end) for w in ws] == [(0, 1)]


def test_all_returned_windows_are_feasible_for_same_thresholds():
    df = load_weather()
    for hs_thr, wind_thr in [(0.5, 8.0), (1.5, 15.0), (3.0, 25.0)]:
        for w in windows_from_weather(df, 24 * 30, 14, hs_thr, wind_thr):
            assert feasible(w, hs_thr, wind_thr)
            assert 0 <= w.start < w.end <= 14 * 24


def test_stricter_thresholds_never_give_more_good_hours():
    df = load_weather()

    def hours(hs, wd):
        return sum(w.end - w.start for w in windows_from_weather(df, 0, 30, hs, wd))

    assert hours(0.5, 6.0) <= hours(1.0, 10.0) <= hours(1.5, 15.0) <= hours(3.0, 25.0)


def test_windows_are_sorted_non_overlapping_with_unique_ids():
    ws = windows_from_weather(load_weather(), 24 * 100, 21, 1.5, 15.0)
    assert [w.win_id for w in ws] == sorted({w.win_id for w in ws})
    for a, b in zip(ws, ws[1:]):
        assert a.end < b.start  # między oknami zawsze jest przynajmniej 1 h złej pogody


def test_start_beyond_data_gives_no_windows_instead_of_crash():
    df = _df([0.5] * 10, [5] * 10)
    assert windows_from_weather(df, 1000, 1, 1.5, 15.0) == []


def test_scenarios_cover_all_months_and_fit_in_data():
    df = load_weather()
    sc = available_scenarios(df)
    assert len(sc) == 3 * 12
    for label, start_h in sc.items():
        assert 0 <= start_h and start_h + 30 * 24 <= len(df)


def test_winter_has_fewer_good_hours_than_summer():
    df = load_weather()
    sc = available_scenarios(df)
    jan = sum(w.end - w.start for w in windows_from_weather(df, sc[next(k for k in sc if "stycz" in k.lower())], 30, 1.5, 15.0))
    jul = sum(w.end - w.start for w in windows_from_weather(df, sc[next(k for k in sc if "lip" in k.lower())], 30, 1.5, 15.0))
    assert jan < jul


@pytest.mark.parametrize("month_idx", range(12))
def test_planning_on_real_weather_keeps_invariants(month_idx):
    df = load_weather()
    start_h = list(available_scenarios(df).values())[month_idx]
    windows = windows_from_weather(df, start_h, 14, 1.5, 15.0)
    faults = gen_faults(n=20, seed=month_idx)
    vessels = gen_vessels()
    schedule, total = plan_repairs(faults, windows, vessels)
    assert_schedule_invariants(faults, windows, vessels, schedule, total)


def test_wind_from_weather_is_aligned_with_window_hours():
    df = _df([0.5] * 30, list(range(30)))
    assert wind_from_weather(df, 2, 1) == [float(v) for v in range(2, 26)]


# ------------------------------
#   Więcej lat, wiatr na 100 m, wykres okien
# ------------------------------


def test_data_covers_several_years_without_gaps():
    df = load_weather()
    assert set(df["time"].dt.year) == {2023, 2024, 2025}
    assert (df["time"].diff().dropna() == pd.Timedelta("1h")).all()
    labels = available_scenarios(df)
    assert {"Styczeń 2023", "Lipiec 2024", "Grudzień 2025"} <= set(labels)


def test_production_wind_comes_from_100_m_measurement():
    df = _df([0.5, 0.5], [5.0, 5.0])
    df["wind100_ms"] = [10.0, float("nan")]
    series = wind_from_weather(df, 0, 1)
    # seria jest przeliczana na 10 m, więc krzywa mocy odtwarza wiatr na piaście (140 m) z pomiaru na 100 m
    assert series[0] * HUB_WIND_FACTOR == pytest.approx(10.0 * 1.4**0.11)
    assert series[1] == 5.0  # brak pomiaru na 100 m: wiatr 10 m


def test_safety_windows_still_use_10_m_wind():
    df = _df([0.5] * 3, [5.0] * 3)
    df["wind100_ms"] = [30.0] * 3
    assert [(w.start, w.end) for w in windows_from_weather(df, 0, 1, 1.5, 15.0)] == [(0, 3)]


def test_weather_chart_marks_windows_and_thresholds():
    df = _df([0.5, 3.0, 0.5], [5.0, 5.0, 5.0])
    windows = windows_from_weather(df, 0, 1, 1.5, 15.0)
    charts = weather_charts(windows, 24, 1.5, 15.0, df)
    assert len(charts) == 2  # fala i wiatr
    text = str([c.to_dict() for c in charts])
    assert "Hs [m]" in text and "Wiatr [m/s]" in text and "Okno pogodowe" in text
    # złożony wykres (vconcat) nie dopasowuje się w Streamlit do szerokości ekranu telefonu
    assert "vconcat" not in text
    # pogoda losowa nie ma pomiarów godzinowych: same okna
    assert len(weather_charts(windows, 24, 1.5, 15.0)) == 1


def test_bands_only_chart_is_tall_enough_to_show_the_windows():
    # wysokość obejmuje oś, tytuł i legendę; przy 80 px na same pasy nie zostawało nic
    windows = [Window("W001", 0, 12, 1.0, 8.0)]
    assert weather_charts(windows, 24, 1.5, 15.0)[0].height >= 150
