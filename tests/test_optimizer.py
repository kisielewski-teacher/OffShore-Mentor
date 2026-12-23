import pulp
import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from planner.optimizer import solve_optimal_schedule, unassigned_weighted_count
from planner.plan import (
    Fault,
    Vessel,
    Window,
    gen_faults,
    gen_vessels,
    gen_windows,
    plan_repairs,
    total_lost_energy_mwh,
)
from planner.weather import available_scenarios, load_weather, wind_from_weather, windows_from_weather
from tests._helpers import assert_schedule_invariants
from tests.test_planner import SPREAD_WINDOWS, _crew_vessel, _seq_fault, assert_crew_rest


def test_single_fault_single_window_single_vessel_is_optimal_and_matches_formula():
    fault = Fault(
        fault_id="F001", turbine_id="T001", reported_h=0,
        repair_hours=4, priority=1, lat=55.0, lon=16.9,
    )
    window = Window(win_id="W001", start=0, end=100, hs_m=0.5, wind_ms=5.0)
    vessel = Vessel(vessel_id="V01", name="Test Vessel", teams=1, speed_kn=12.0, day_cost_pln=1000.0)

    schedule, cost, meta = solve_optimal_schedule([fault], [window], [vessel])

    assert meta["status"] == "optimal"
    assert len(schedule) == 1
    row = schedule[0]
    assert row["start"] is not None
    assert row["vessel_id"] == "V01"
    assert cost > 0
    assert row["cost_pln"] == pytest.approx(cost)


def test_optimal_picks_cheaper_vessel_where_greedy_heuristic_does_not():
    # Statek droższy jest PIERWSZY na liście - plan_repairs (first-fit) go
    # wybierze, solver optymalny powinien wybrać tańszy (ten sam efekt: obie
    # naprawy dają się wykonać w tym samym oknie, więc jedyna różnica to koszt).
    fault = Fault(
        fault_id="F001", turbine_id="T001", reported_h=0,
        repair_hours=4, priority=1, lat=55.0, lon=16.9,
    )
    window = Window(win_id="W001", start=0, end=100, hs_m=0.5, wind_ms=5.0)
    expensive = Vessel(vessel_id="V_EXP", name="Expensive", teams=1, speed_kn=12.0, day_cost_pln=100_000.0)
    cheap = Vessel(vessel_id="V_CHEAP", name="Cheap", teams=1, speed_kn=12.0, day_cost_pln=1_000.0)

    sched_h, cost_h = plan_repairs([fault], [window], [expensive, cheap])
    sched_o, cost_o, meta = solve_optimal_schedule([fault], [window], [expensive, cheap])

    assert sched_h[0]["vessel_id"] == "V_EXP"
    assert meta["status"] == "optimal"
    assert sched_o[0]["vessel_id"] == "V_CHEAP"
    assert cost_o < cost_h


def test_no_candidates_short_circuits_without_calling_solver():
    faults = gen_faults(n=5, seed=1)
    windows = gen_windows(seed=1)
    vessels = gen_vessels()

    schedule, cost, meta = solve_optimal_schedule(
        faults, windows, vessels, hs_thr=0.0, wind_thr=0.0
    )

    assert meta["status"] == "no_candidates"
    assert cost == 0.0
    assert meta["runtime_s"] < 0.5
    assert all(row["start"] is None for row in schedule)


def test_no_faults_returns_empty_schedule():
    schedule, cost, meta = solve_optimal_schedule([], gen_windows(), gen_vessels())
    assert schedule == []
    assert cost == 0.0
    assert meta["status"] == "no_candidates"


def test_no_vessels_leaves_everything_unplanned():
    faults = gen_faults(n=5, seed=1)
    windows = gen_windows(seed=1)
    schedule, cost, meta = solve_optimal_schedule(faults, windows, vessels=[])
    assert cost == 0.0
    assert meta["status"] == "no_candidates"
    assert all(row["start"] is None for row in schedule)


def test_schedule_shape_matches_plan_repairs_row_keys():
    faults = gen_faults(n=3, seed=2)
    windows = gen_windows(seed=2)
    vessels = gen_vessels()

    sched_h, _ = plan_repairs(faults, windows, vessels)
    sched_o, _, _ = solve_optimal_schedule(faults, windows, vessels)

    assert set(sched_h[0].keys()) <= set(sched_o[0].keys()) | {"note"}
    for row in sched_o:
        assert "fault_id" in row and "start" in row and "cost_pln" in row


def test_unassigned_weighted_count_sums_priority_weights():
    faults = [
        Fault(fault_id="A", turbine_id="TA", reported_h=0, repair_hours=4, priority=1, lat=55.0, lon=16.9),
        Fault(fault_id="B", turbine_id="TB", reported_h=0, repair_hours=4, priority=3, lat=55.0, lon=16.9),
    ]
    schedule = [
        {"fault_id": "A", "start": None},
        {"fault_id": "B", "start": 0},
    ]
    # priority 1 -> weight 3 (see planner.optimizer._URGENCY_WEIGHT); B is assigned so contributes 0
    assert unassigned_weighted_count(faults, schedule) == 3


# ------------------------------
#   Niezmienniki na małych, losowych scenariuszach (solver dowodzi optimum)
# ------------------------------


@settings(max_examples=15, suppress_health_check=[HealthCheck.too_slow], deadline=None)
@given(seed=st.integers(min_value=0, max_value=200), n=st.integers(min_value=0, max_value=8))
def test_optimal_schedule_satisfies_generic_invariants(seed, n):
    faults = gen_faults(n=n, seed=seed)
    windows = gen_windows(horizon_days=5, seed=seed)
    vessels = gen_vessels()

    schedule, cost, meta = solve_optimal_schedule(faults, windows, vessels, time_limit_s=3.0)
    assert_schedule_invariants(faults, windows, vessels, schedule, cost)
    assert meta["status"] in ("optimal", "time_limit", "no_candidates")


@pytest.mark.parametrize("n", [3, 5, 8, 12])
def test_optimal_is_never_worse_than_heuristic_on_combined_objective(n):
    # Jedyny dowodliwy invariant porównawczy: gdy solver DOWIÓDŁ optimum,
    # połączony cel wagowy (BIG*unassigned_weighted + koszt) dla optimum musi
    # być <= niż dla heurystyki. NIE testujemy cost_opt <= cost_heurystyka w
    # izolacji - to nieprawda w ogólności (optimum może zaakceptować wyższy
    # koszt w zamian za mniej nieobsłużonych pilnych usterek).
    faults = gen_faults(n=n, seed=100 + n)
    windows = gen_windows(horizon_days=5, seed=100 + n)
    vessels = gen_vessels()

    sched_h, cost_h = plan_repairs(faults, windows, vessels)
    sched_o, cost_o, meta = solve_optimal_schedule(faults, windows, vessels, time_limit_s=5.0)

    if meta["status"] != "optimal":
        pytest.skip("solver nie dowiódł optimum w limicie czasu dla tej instancji")

    big_m = meta["big_m"]
    obj_h = big_m * unassigned_weighted_count(faults, sched_h) + cost_h
    obj_o = big_m * unassigned_weighted_count(faults, sched_o) + cost_o

    assert obj_o <= obj_h + 1e-6
    assert unassigned_weighted_count(faults, sched_o) <= unassigned_weighted_count(faults, sched_h)


# ------------------------------
#   Wartość utraconej energii w celu solvera
# ------------------------------

_VESSEL_A = Vessel(vessel_id="A", name="A", teams=1, speed_kn=12.0, day_cost_pln=1_000.0)
_VESSEL_B = Vessel(vessel_id="B", name="B", teams=1, speed_kn=12.0, day_cost_pln=1_000.0)


def _one_fault(**kw):
    base = dict(fault_id="F001", turbine_id="T001", reported_h=0, repair_hours=4,
                priority=1, lat=55.0, lon=16.9, power_mw=15.0)
    base.update(kw)
    return Fault(**base)


def test_energy_price_makes_solver_repair_earlier():
    # Późne okno: tańszy statek nie istnieje, koszt ten sam - liczy się tylko przestój.
    windows = [Window("LATE", 200, 260, 0.5, 5.0), Window("EARLY", 0, 60, 0.5, 5.0)]
    sched, _, meta = solve_optimal_schedule(
        [_one_fault()], windows, [_VESSEL_A], energy_price_pln_mwh=500.0, horizon_h=336,
    )
    assert meta["status"] == "optimal"
    assert sched[0]["win_id"] == "EARLY"


def test_energy_price_can_justify_more_expensive_vessel():
    fast = Vessel(vessel_id="FAST", name="F", teams=1, speed_kn=30.0, day_cost_pln=2_000.0)
    slow = Vessel(vessel_id="SLOW", name="S", teams=1, speed_kn=8.0, day_cost_pln=1_000.0)
    windows = [Window("W", 0, 60, 0.5, 5.0)]
    args = ([_one_fault()], windows, [slow, fast])
    cheap, _, _ = solve_optimal_schedule(*args)
    rich, _, _ = solve_optimal_schedule(
        *args, energy_price_pln_mwh=1000.0, horizon_h=336, wind=[10.0] * 336,
    )
    assert cheap[0]["vessel_id"] == "SLOW"
    assert rich[0]["vessel_id"] == "FAST"


def test_repairing_stays_more_important_than_energy_value():
    # Nawet gdy naprawa nic nie oszczędza (cisza), solver nadal ją planuje.
    sched, _, _ = solve_optimal_schedule(
        [_one_fault()], [Window("W", 0, 60, 0.5, 5.0)], [_VESSEL_A, _VESSEL_B],
        energy_price_pln_mwh=500.0, horizon_h=336, wind=[0.0] * 336,
    )
    assert sched[0]["start"] is not None


# ------------------------------
#   Kolejne operacje w jednym oknie (solver)
# ------------------------------


def test_solver_plans_back_to_back_repairs_in_one_window():
    faults = [_one_fault(), _one_fault(fault_id="F002", turbine_id="T002")]
    windows = [Window("W", 0, 48, 0.5, 5.0)]
    schedule, cost, meta = solve_optimal_schedule(faults, windows, [_VESSEL_A])
    assert meta["status"] == "optimal"
    assert_schedule_invariants(faults, windows, [_VESSEL_A], schedule, cost)
    assert all(r["start"] is not None for r in schedule)


@pytest.mark.parametrize("seed", [1, 42, 77])
def test_solver_is_never_worse_than_heuristic_on_big_instance(seed):
    faults = gen_faults(n=40, seed=seed)
    windows = gen_windows(horizon_days=14, seed=seed)
    vessels = gen_vessels()
    wind = [10.0] * 336

    sched_h, cost_h = plan_repairs(faults, windows, vessels)
    sched_o, cost_o, meta = solve_optimal_schedule(
        faults, windows, vessels, energy_price_pln_mwh=500.0, horizon_h=336, wind=wind,
    )
    assert_schedule_invariants(faults, windows, vessels, sched_o, cost_o)

    def score(s, c):
        return (unassigned_weighted_count(faults, s),
                c + 500.0 * total_lost_energy_mwh(faults, s, 336, wind))

    unplanned_h, money_h = score(sched_h, cost_h)
    unplanned_o, money_o = score(sched_o, cost_o)
    assert unplanned_o <= unplanned_h
    if unplanned_o == unplanned_h:
        assert money_o <= money_h * 1.0001


# ------------------------------
#   Dniówki i czas pracy załóg (solver)
# ------------------------------


def _team_vessel(vid, teams, cost):
    return Vessel(vessel_id=vid, name=vid, teams=teams, speed_kn=30.0, day_cost_pln=cost)


def test_solver_shares_one_day_rate_between_repairs():
    # dwie naprawy jednym droższym statkiem (jedna dniówka) są tańsze niż dwa tańsze statki
    big = _team_vessel("BIG", 2, 1500.0)
    small = [_team_vessel("S1", 1, 1000.0)]
    faults = [_one_fault(repair_hours=6), _one_fault(fault_id="F002", turbine_id="T002", repair_hours=6)]
    # operacja 8 h: jeden zespół zrobi tylko jedną na dobę
    small.append(_team_vessel("S2", 1, 1000.0))
    schedule, cost, meta = solve_optimal_schedule(faults, [Window("W", 0, 17, 0.5, 5.0)], [big] + small)
    assert meta["status"] == "optimal"
    assert cost == 1500.0
    assert {r["vessel_id"] for r in schedule} == {"BIG"}


def test_solver_respects_single_team_rest():
    faults = [_one_fault(fault_id=f"F{i}", turbine_id=f"T{i}") for i in range(3)]
    schedule, _, _ = solve_optimal_schedule(faults, [Window("W", 0, 23, 0.5, 5.0)], [_team_vessel("S", 1, 1000.0)])
    assert sum(r["start"] is not None for r in schedule) == 2


@pytest.mark.parametrize("second_window, planned", [((12, 18), 1), ((17, 23), 2)])
def test_solver_keeps_eleven_hours_of_rest(second_window, planned):
    faults = [_one_fault(), _one_fault(fault_id="F002", turbine_id="T002")]
    windows = [Window("W1", 0, 6, 0.5, 5.0), Window("W2", *second_window, 0.5, 5.0)]
    schedule, _, meta = solve_optimal_schedule(faults, windows, [_team_vessel("S", 1, 1000.0)])
    assert meta["status"] == "optimal"
    assert sum(r["start"] is not None for r in schedule) == planned


@pytest.mark.parametrize("seed", [3, 42])
def test_solver_plans_keep_crew_rest_on_real_data(seed):
    vessels = gen_vessels()
    schedule, _, _ = solve_optimal_schedule(
        gen_faults(n=30, seed=seed), gen_windows(14, seed=seed), vessels,
        energy_price_pln_mwh=500.0, horizon_h=336,
    )
    assert_crew_rest(schedule, vessels)


def test_solver_keeps_48_hour_week_of_single_team():
    faults = [_seq_fault(f"F{i}") for i in range(10)]
    vessels = [_crew_vessel(1)]
    sched, _, _ = solve_optimal_schedule(faults, [Window("W", 0, 168, 0.5, 5.0)], vessels)
    assert sum(r["start"] is not None for r in sched) == 8
    assert_crew_rest(sched, vessels)


def test_solver_keeps_weekly_rest_of_single_team():
    faults = [_seq_fault(f"F{i}") for i in range(6)]
    vessels = [_crew_vessel(1)]
    sched, _, _ = solve_optimal_schedule(faults, SPREAD_WINDOWS, vessels)
    assert sum(r["start"] is not None for r in sched) == 5
    assert_crew_rest(sched, vessels)


def test_solver_keeps_96_hour_week_of_two_teams():
    faults = [_seq_fault(f"F{i}") for i in range(18)]
    vessels = [_crew_vessel(2)]
    sched, _, _ = solve_optimal_schedule(faults, [Window("W", 0, 168, 0.5, 5.0)], vessels)
    assert sum(r["start"] is not None for r in sched) == 16
    assert_crew_rest(sched, vessels)


# Testy jakości dostają więcej czasu niż aplikacja (8 s): przy testach równoległych
# i zajętym procesorze solver w 8 s nie zdąża poprawić planu.
QUALITY_TIME_LIMIT_S = 24.0


def test_solver_improves_heuristic_on_large_model():
    """Lipiec 2024, 30 usterek: model za duży, by CBC rozwiązał go w całości w limicie."""
    faults, vessels, data = gen_faults(30), gen_vessels(), load_weather()
    start = available_scenarios(data)["Lipiec 2024"]
    windows = windows_from_weather(data, start, 14, 1.5, 15.0)
    wind = wind_from_weather(data, start, 14)

    def total(schedule, cost):
        return cost + 500 * total_lost_energy_mwh(faults, schedule, 336, wind)

    heuristic = plan_repairs(faults, windows, vessels)
    schedule, cost, meta = solve_optimal_schedule(
        faults, windows, vessels, energy_price_pln_mwh=500, horizon_h=336, wind=wind,
        time_limit_s=QUALITY_TIME_LIMIT_S,
    )
    assert total(schedule, cost) < 0.95 * total(*heuristic)
    assert meta["status"] == "time_limit"
    assert_schedule_invariants(faults, windows, vessels, schedule, cost)
    assert_crew_rest(schedule, vessels)


@pytest.mark.parametrize("n", [5, 30])  # model liczony w całości i częściami
def test_solver_crash_keeps_heuristic_plan(monkeypatch, n):
    def crash(self, lp, **kwargs):
        raise pulp.PulpSolverError("CBC padł")

    monkeypatch.setattr(pulp.PULP_CBC_CMD, "actualSolve", crash)
    faults, vessels, data = gen_faults(n), gen_vessels(), load_weather()
    windows = windows_from_weather(data, available_scenarios(data)["Lipiec 2024"], 14, 1.5, 15.0)
    heuristic, heuristic_cost = plan_repairs(faults, windows, vessels)
    schedule, cost, meta = solve_optimal_schedule(faults, windows, vessels)
    assert meta["status"] == "time_limit"
    assert sum(r["start"] is not None for r in schedule) == sum(r["start"] is not None for r in heuristic)
    assert cost == heuristic_cost
    assert_schedule_invariants(faults, windows, vessels, schedule, cost)


def test_solver_improves_heuristic_when_crews_are_the_bottleneck():
    """Lipiec 2024, 40 usterek: pogoda dobra, brakuje godzin załóg."""
    faults, vessels, data = gen_faults(40), gen_vessels(), load_weather()
    start = available_scenarios(data)["Lipiec 2024"]
    windows = windows_from_weather(data, start, 14, 1.5, 15.0)
    wind = wind_from_weather(data, start, 14)

    def total(schedule, cost):
        return cost + 500 * total_lost_energy_mwh(faults, schedule, 336, wind)

    heuristic, heuristic_cost = plan_repairs(faults, windows, vessels)
    schedule, cost, _ = solve_optimal_schedule(
        faults, windows, vessels, energy_price_pln_mwh=500, horizon_h=336, wind=wind,
        time_limit_s=QUALITY_TIME_LIMIT_S,
    )
    assert total(schedule, cost) < 0.97 * total(heuristic, heuristic_cost)
    assert unassigned_weighted_count(faults, schedule) <= unassigned_weighted_count(faults, heuristic)
    assert_schedule_invariants(faults, windows, vessels, schedule, cost)
    assert_crew_rest(schedule, vessels)
