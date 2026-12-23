"""Testy logiki trybu Mentor (diagnozy niezaplanowanych napraw i eksperymenty „co jeśli”)."""
import itertools
import math

import pytest
from hypothesis import given, settings, strategies as st

from planner.mentor import (
    EXPERIMENTS,
    FLEET_MAX_PER_TYPE,
    QUIZ,
    TASKS,
    evaluate_task,
    diagnose_unplanned,
    run_experiment,
    summarize_reasons,
)
from planner.plan import (
    Fault,
    Vessel,
    Window,
    gen_faults,
    gen_vessels,
    gen_windows,
    plan_repairs,
)

VESSEL = Vessel(vessel_id="V01", name="T", teams=1, speed_kn=100.0, day_cost_pln=1000.0)


def _fault(**kw):
    base = dict(fault_id="F1", turbine_id="T1", reported_h=0, repair_hours=4,
                priority=1, lat=55.0, lon=16.9)
    base.update(kw)
    return Fault(**base)


def _diag(fault, windows, vessels=(VESSEL,), hs=1.5, wind=15.0):
    return diagnose_unplanned(fault, list(windows), list(vessels), hs, wind)


def test_no_window_under_thresholds():
    code, text = _diag(_fault(), [Window("W1", 0, 48, 2.5, 5.0)])
    assert code == "NO_WINDOW" and "Hs" in text


def test_no_windows_at_all():
    assert _diag(_fault(), [])[0] == "NO_WINDOW"


def test_fault_reported_after_last_good_window():
    code, _ = _diag(_fault(reported_h=100), [Window("W1", 0, 48, 0.5, 5.0)])
    assert code == "AFTER_WINDOWS"


def test_window_too_short_for_operation():
    # tranzyt przy 100 w. to kilka godzin; naprawa 10 h nie mieści się w oknie 10 h
    code, text = _diag(_fault(repair_hours=10), [Window("W1", 0, 8, 0.5, 5.0)])
    assert code == "TOO_SHORT" and "10" in text


def test_vessels_busy_when_window_would_fit():
    code, _ = _diag(_fault(), [Window("W1", 0, 48, 0.5, 5.0)])
    assert code == "BUSY"


def test_every_unplanned_fault_in_real_runs_gets_a_known_reason():
    known = {"NO_WINDOW", "AFTER_WINDOWS", "TOO_SHORT", "BUSY"}
    faults = gen_faults(n=60, seed=3)
    windows = gen_windows(14, seed=3)
    vessels = gen_vessels(count=1)
    schedule, _ = plan_repairs(faults, windows, vessels)
    by_id = {f.fault_id: f for f in faults}
    unplanned = [r for r in schedule if r["start"] is None]
    assert unplanned
    for r in unplanned:
        code, text = diagnose_unplanned(by_id[r["fault_id"]], windows, vessels, 1.5, 15.0)
        assert code in known and text


def test_summarize_reasons_counts():
    s = summarize_reasons([("BUSY", "a"), ("BUSY", "b"), ("NO_WINDOW", "c")])
    assert s == {"BUSY": 2, "NO_WINDOW": 1}


@pytest.mark.parametrize("key", list(EXPERIMENTS))
def test_experiment_reports_before_and_after(key):
    faults = gen_faults(n=30, seed=5)
    res = run_experiment(
        key, faults, lambda hs, wd: gen_windows(14, seed=5), gen_vessels(),
        hs_thr=1.5, wind_thr=15.0, horizon_h=14 * 24,
    )
    for side in ("before", "after"):
        r = res[side]
        assert r["planned"] + r["unplanned"] == 30
        assert r["cost"] >= 0 and r["lost_mwh"] >= 0 and not math.isnan(r["lost_mwh"])
    assert res["label"]


def test_extra_vessel_never_reduces_planned_repairs():
    faults = gen_faults(n=40, seed=11)
    res = run_experiment(
        "extra_vessel", faults, lambda hs, wd: gen_windows(14, seed=11), gen_vessels(count=1),
        hs_thr=1.5, wind_thr=15.0, horizon_h=14 * 24,
    )
    assert res["after"]["planned"] >= res["before"]["planned"]


@settings(max_examples=25, deadline=None)
@given(seed=st.integers(0, 300), hs=st.floats(0.5, 3.0), wind=st.floats(5.0, 20.0))
def test_looser_thresholds_never_reduce_planned_on_synthetic_weather(seed, hs, wind):
    faults = gen_faults(n=25, seed=seed)
    res = run_experiment(
        "loose_hs", faults, lambda h, w: gen_windows(14, seed=seed), gen_vessels(),
        hs_thr=hs, wind_thr=wind, horizon_h=14 * 24,
    )
    assert res["after"]["planned"] >= res["before"]["planned"]


def test_unknown_experiment_is_rejected():
    with pytest.raises(KeyError):
        run_experiment("nope", [], lambda h, w: [], [], 1.5, 15.0, 336)


def test_experiment_uses_hourly_wind_and_reports_money():
    faults = gen_faults(n=10, seed=5)
    res = run_experiment(
        "extra_vessel", faults, lambda h, w: gen_windows(14, seed=5), gen_vessels(),
        hs_thr=1.5, wind_thr=15.0, horizon_h=14 * 24,
        wind=[0.0] * (14 * 24), energy_price=500.0,
    )
    for side in ("before", "after"):
        assert res[side]["lost_mwh"] == 0.0 and res[side]["lost_pln"] == 0.0


def test_experiment_money_is_energy_times_price():
    res = run_experiment(
        "extra_vessel", gen_faults(n=10, seed=5), lambda h, w: gen_windows(14, seed=5), gen_vessels(),
        hs_thr=1.5, wind_thr=15.0, horizon_h=14 * 24, energy_price=400.0,
    )
    assert res["before"]["lost_pln"] == pytest.approx(400.0 * res["before"]["lost_mwh"])


def test_operation_too_long_for_every_crew_is_explained():
    code, text = _diag(_fault(repair_hours=16), [Window("W1", 0, 48, 0.5, 5.0)])
    assert code == "CREW_LIMIT" and "12" in text


# ------------------------------
#   Zadania z celem: wybór floty
# ------------------------------

ALL_FLEETS = list(itertools.product(range(FLEET_MAX_PER_TYPE + 1), repeat=3))


def _solutions(task):
    return [f for f in ALL_FLEETS if evaluate_task(task, f)["passed"]]


@pytest.mark.parametrize("task", TASKS, ids=lambda t: t.key)
def test_task_is_solvable_but_not_with_the_default_or_the_biggest_fleet(task):
    solutions = _solutions(task)
    assert 1 <= len(solutions) <= 6
    assert (1, 1, 1) not in solutions
    assert (FLEET_MAX_PER_TYPE,) * 3 not in solutions


def test_task_result_reports_each_goal():
    result = evaluate_task(TASKS[0], (1, 1, 1))
    assert result["planned"] == 28
    assert result["rent"] == 1_318_000
    assert result["total"] > result["rent"]
    assert [ok for _, ok in result["goals"]] == [False, True]
    assert result["passed"] is False


def test_task_with_empty_fleet_plans_nothing_and_fails():
    result = evaluate_task(TASKS[0], (0, 0, 0))
    assert (result["planned"], result["rent"], result["passed"]) == (0, 0, False)


@pytest.mark.parametrize("counts", [(3, 0, 0), (-1, 1, 1), (1, 1)])
def test_task_rejects_impossible_fleet(counts):
    with pytest.raises(ValueError):
        evaluate_task(TASKS[0], counts)


def test_quiz_questions_are_well_formed():
    assert len(QUIZ) >= 4
    for q in QUIZ:
        assert len(q.options) == len(set(q.options)) >= 3
        assert 0 <= q.correct < len(q.options)
        assert q.explanation
    assert len({q.correct for q in QUIZ}) > 1  # poprawna nie zawsze na tym samym miejscu
