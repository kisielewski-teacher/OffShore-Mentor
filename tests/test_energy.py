"""Testy wskaźnika straconej energii (MWh)."""
import math

import pytest
from hypothesis import given, settings, strategies as st

from planner.plan import (
    CAPACITY_FACTOR,
    TURBINE_POWERS_MW,
    Fault,
    Vessel,
    capacity_factor,
    gen_faults,
    gen_vessels,
    gen_windows,
    lost_energy_mwh,
    plan_repairs,
    synthetic_wind,
    total_lost_energy_mwh,
)

FIRST_FAULT_SEED_42 = (17, 6, 1, 55.05577, 16.71)


def _fault(**kw):
    base = dict(fault_id="F1", turbine_id="T1", reported_h=0, repair_hours=4,
                priority=1, lat=55.0, lon=16.9)
    base.update(kw)
    return Fault(**base)


def test_default_power_is_positive():
    assert _fault().power_mw > 0


def test_scheduled_fault_loss_is_power_times_cf_times_downtime():
    # przestój = od zgłoszenia (h=2) do końca naprawy: start 10, tranzyt 3, naprawa 4 -> 17
    f = _fault(reported_h=2, repair_hours=4, power_mw=10.0)
    row = {"fault_id": "F1", "start": 10, "end": 10 + 3 + 4 + 3}
    assert lost_energy_mwh(f, row, horizon_h=100) == pytest.approx(10.0 * CAPACITY_FACTOR * (17 - 2))


def test_unscheduled_fault_loss_runs_to_horizon():
    f = _fault(reported_h=24, power_mw=10.0)
    row = {"fault_id": "F1", "start": None, "end": None}
    assert lost_energy_mwh(f, row, horizon_h=48) == pytest.approx(10.0 * CAPACITY_FACTOR * 24)


def test_fault_reported_after_horizon_loses_nothing():
    f = _fault(reported_h=100)
    row = {"fault_id": "F1", "start": None, "end": None}
    assert lost_energy_mwh(f, row, horizon_h=48) == 0.0


def test_later_repair_loses_more():
    f = _fault(power_mw=10.0)
    early = {"fault_id": "F1", "start": 0, "end": 4}
    late = {"fault_id": "F1", "start": 20, "end": 24}
    assert lost_energy_mwh(f, late, 100) > lost_energy_mwh(f, early, 100)


def test_total_matches_sum_and_ignores_missing_rows():
    faults = [_fault(fault_id="A", power_mw=10.0), _fault(fault_id="B", power_mw=5.0)]
    schedule = [{"fault_id": "A", "start": 0, "end": 4}]  # B bez wiersza = niezaplanowana
    expected = 10.0 * CAPACITY_FACTOR * 4 + 5.0 * CAPACITY_FACTOR * 48
    assert total_lost_energy_mwh(faults, schedule, 48) == pytest.approx(expected)


def test_total_on_empty_input_is_zero():
    assert total_lost_energy_mwh([], [], 48) == 0.0


@settings(max_examples=40, deadline=None)
@given(n=st.integers(0, 25), seed=st.integers(0, 500), days=st.integers(1, 14))
def test_total_is_finite_and_nonnegative_on_real_plans(n, seed, days):
    faults = gen_faults(n=n, seed=seed)
    windows = gen_windows(horizon_days=days, seed=seed)
    schedule, _ = plan_repairs(faults, windows, gen_vessels(seed=seed))
    total = total_lost_energy_mwh(faults, schedule, days * 24)
    assert math.isfinite(total) and total >= 0.0


def test_more_vessels_do_not_increase_loss():
    faults = gen_faults(n=20, seed=7)
    windows = gen_windows(horizon_days=14, seed=7)
    vs = gen_vessels(seed=7, count=1)
    s1, _ = plan_repairs(faults, windows, vs)
    s3, _ = plan_repairs(faults, windows, gen_vessels(seed=7, count=3))
    h = 14 * 24
    assert total_lost_energy_mwh(faults, s3, h) <= total_lost_energy_mwh(faults, s1, h) + 1e-9


def test_nan_start_from_dataframe_counts_as_unscheduled():
    """Regresja: po przejściu przez DataFrame None staje się NaN; usterka niezaplanowana
    musi nadal liczyć stratę do końca horyzontu (wcześniej było to 0)."""
    import pandas as pd

    faults = gen_faults(n=80, seed=42)
    schedule, _ = plan_repairs(faults, gen_windows(), gen_vessels())
    assert any(r["start"] is None for r in schedule)
    from_dicts = total_lost_energy_mwh(faults, schedule, 14 * 24)
    from_frame = total_lost_energy_mwh(faults, pd.DataFrame(schedule).to_dict("records"), 14 * 24)
    assert from_frame == pytest.approx(from_dicts)


def test_single_nan_row():
    f = _fault(reported_h=24, power_mw=10.0)
    row = {"fault_id": "F1", "start": float("nan"), "end": float("nan")}
    assert lost_energy_mwh(f, row, horizon_h=48) == pytest.approx(10.0 * CAPACITY_FACTOR * 24)


# ------------------------------
#   Moc turbin, krzywa mocy, wiatr godzinowy, cena
# ------------------------------


def test_turbine_power_is_drawn_from_catalogue_and_varies():
    powers = [f.power_mw for f in gen_faults(n=60, seed=1)]
    assert set(powers) <= set(TURBINE_POWERS_MW)
    assert len(set(powers)) > 1
    assert powers == [f.power_mw for f in gen_faults(n=60, seed=1)]


def test_drawing_power_does_not_change_other_fault_data():
    f = gen_faults(n=30, seed=42)[0]
    assert (f.reported_h, f.repair_hours, f.priority, f.lat, f.lon) == FIRST_FAULT_SEED_42


@pytest.mark.parametrize("v10, expected", [
    (0.0, 0.0),   # cisza
    (2.0, 0.0),   # poniżej startu turbiny także po przeliczeniu na piastę
    (10.0, 1.0),  # moc znamionowa
    (20.0, 0.0),  # sztorm: na piaście > 25 m/s, turbina wyłączona
])
def test_power_curve_points(v10, expected):
    assert capacity_factor(v10) == pytest.approx(expected)


@given(v=st.floats(0.0, 18.0), dv=st.floats(0.0, 0.5))
def test_power_curve_is_bounded_and_monotonic_below_cut_out(v, dv):
    a, b = capacity_factor(v), capacity_factor(v + dv)
    assert 0.0 <= a <= 1.0
    if (v + dv) <= 18.0:
        assert b >= a


@pytest.mark.parametrize("bad", [None, float("nan"), -1.0])
def test_missing_or_invalid_wind_falls_back_to_average(bad):
    assert capacity_factor(bad) == CAPACITY_FACTOR


def test_loss_follows_hourly_wind():
    f = _fault(reported_h=0, power_mw=10.0)
    row = {"fault_id": "F1", "start": None, "end": None}
    # 2 h pełnej mocy, 2 h ciszy
    assert lost_energy_mwh(f, row, 4, wind=[10.0, 10.0, 0.0, 0.0]) == pytest.approx(20.0)


def test_hours_beyond_wind_series_use_average():
    f = _fault(reported_h=0, power_mw=10.0)
    row = {"fault_id": "F1", "start": None, "end": None}
    got = lost_energy_mwh(f, row, 3, wind=[10.0])
    assert got == pytest.approx(10.0 * (1.0 + 2 * CAPACITY_FACTOR))


def test_total_passes_wind_through():
    faults = [_fault(fault_id="A", power_mw=10.0)]
    assert total_lost_energy_mwh(faults, [], 5, wind=[0.0] * 5) == 0.0


def test_synthetic_wind_covers_horizon_and_matches_windows():
    windows = gen_windows(horizon_days=14, seed=3)
    wind = synthetic_wind(windows, 14 * 24, seed=3)
    assert len(wind) == 14 * 24
    assert all(0.0 <= v <= 30.0 for v in wind)
    for w in windows:
        assert set(wind[w.start:w.end]) == {w.wind_ms}
    assert wind == synthetic_wind(windows, 14 * 24, seed=3)
