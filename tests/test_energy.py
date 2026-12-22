"""Testy wskaźnika straconej energii (MWh)."""
import math

import pytest
from hypothesis import given, settings, strategies as st

from planner.plan import (
    CAPACITY_FACTOR,
    Fault,
    Vessel,
    gen_faults,
    gen_vessels,
    gen_windows,
    lost_energy_mwh,
    plan_repairs,
    total_lost_energy_mwh,
)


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

    faults = gen_faults(n=30, seed=42)
    schedule, _ = plan_repairs(faults, gen_windows(), gen_vessels())
    assert any(r["start"] is None for r in schedule)
    from_dicts = total_lost_energy_mwh(faults, schedule, 14 * 24)
    from_frame = total_lost_energy_mwh(faults, pd.DataFrame(schedule).to_dict("records"), 14 * 24)
    assert from_frame == pytest.approx(from_dicts)


def test_single_nan_row():
    f = _fault(reported_h=24, power_mw=10.0)
    row = {"fault_id": "F1", "start": float("nan"), "end": float("nan")}
    assert lost_energy_mwh(f, row, horizon_h=48) == pytest.approx(10.0 * CAPACITY_FACTOR * 24)
