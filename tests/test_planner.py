import math

import pytest

from planner.plan import (
    Fault,
    Vessel,
    Window,
    feasible,
    gen_faults,
    gen_vessels,
    gen_windows,
    haversine,
    plan_repairs,
    transit_time_km,
)


# ------------------------------
#   haversine
# ------------------------------


def test_haversine_zero_distance_for_same_point():
    assert haversine(54.58, 16.86, 54.58, 16.86) == pytest.approx(0.0, abs=1e-9)


def test_haversine_is_symmetric():
    a = haversine(54.58, 16.86, 55.0, 17.1)
    b = haversine(55.0, 17.1, 54.58, 16.86)
    assert a == pytest.approx(b)


def test_haversine_matches_known_reference_distance():
    # Warszawa -> Gdańsk, great-circle reference ~ 283.5 km
    dist = haversine(52.2297, 21.0122, 54.3520, 18.6466)
    assert dist == pytest.approx(283.5, rel=0.02)


# ------------------------------
#   transit_time_km
# ------------------------------


def test_transit_time_km_basic():
    # 18.52 km at 10 knots (18.52 km/h) => 1h
    assert transit_time_km(18.52, 10.0) == pytest.approx(1.0, rel=1e-3)


def test_transit_time_km_zero_speed_is_infinite():
    assert transit_time_km(100.0, 0.0) == float("inf")


def test_transit_time_km_negative_speed_is_infinite():
    assert transit_time_km(100.0, -5.0) == float("inf")


def test_transit_time_km_zero_distance_is_zero():
    assert transit_time_km(0.0, 12.0) == pytest.approx(0.0)


# ------------------------------
#   feasible
# ------------------------------


def test_feasible_within_thresholds():
    w = Window(win_id="W1", start=0, end=10, hs_m=1.0, wind_ms=10.0)
    assert feasible(w, hs_thr=1.5, wind_thr=15.0) is True


def test_feasible_hs_exceeds_threshold():
    w = Window(win_id="W1", start=0, end=10, hs_m=2.0, wind_ms=10.0)
    assert feasible(w, hs_thr=1.5, wind_thr=15.0) is False


def test_feasible_wind_exceeds_threshold():
    w = Window(win_id="W1", start=0, end=10, hs_m=1.0, wind_ms=20.0)
    assert feasible(w, hs_thr=1.5, wind_thr=15.0) is False


def test_feasible_exact_threshold_is_ok():
    w = Window(win_id="W1", start=0, end=10, hs_m=1.5, wind_ms=15.0)
    assert feasible(w, hs_thr=1.5, wind_thr=15.0) is True


# ------------------------------
#   generators
# ------------------------------


def test_gen_faults_count_and_uniqueness():
    faults = gen_faults(n=25, seed=1)
    assert len(faults) == 25
    assert len({f.fault_id for f in faults}) == 25
    assert len({f.turbine_id for f in faults}) == 25


def test_gen_faults_fields_within_expected_ranges():
    faults = gen_faults(n=50, seed=7)
    for f in faults:
        assert 0 <= f.reported_h <= 48
        assert f.repair_hours in {4, 6, 8, 12, 16}
        assert f.priority in {1, 2, 3}
        assert f.lat >= 54.80  # always offshore, per module contract


def test_gen_faults_is_deterministic_for_same_seed():
    a = gen_faults(n=10, seed=42)
    b = gen_faults(n=10, seed=42)
    assert a == b


def test_gen_faults_different_seeds_diverge():
    a = gen_faults(n=10, seed=1)
    b = gen_faults(n=10, seed=2)
    assert a != b


def test_gen_faults_zero_count():
    assert gen_faults(n=0) == []


def test_gen_windows_are_sorted_and_non_overlapping():
    windows = gen_windows(horizon_days=14, seed=1)
    assert len(windows) > 0
    for prev, cur in zip(windows, windows[1:]):
        assert prev.end <= cur.start

    for w in windows:
        assert w.start < w.end
        assert w.end <= 14 * 24
        assert 0.3 <= w.hs_m <= 1.4
        assert 3.0 <= w.wind_ms <= 14.0


def test_gen_vessels_returns_three_named_vessels():
    vessels = gen_vessels()
    assert len(vessels) == 3
    ids = {v.vessel_id for v in vessels}
    assert ids == {"V01", "V02", "V03"}
    for v in vessels:
        assert v.speed_kn > 0
        assert v.day_cost_pln > 0
        assert v.teams >= 1


def test_gen_vessels_default_count_matches_explicit_count_3():
    assert gen_vessels() == gen_vessels(count=3)


def test_gen_vessels_count_1_returns_prefix():
    vessels = gen_vessels(count=1)
    assert len(vessels) == 1
    assert vessels[0].vessel_id == "V01"


def test_gen_vessels_count_above_3_generates_extra_vessels_with_unique_ids():
    vessels = gen_vessels(count=5)
    assert len(vessels) == 5
    ids = [v.vessel_id for v in vessels]
    assert len(set(ids)) == 5
    assert ids[:3] == ["V01", "V02", "V03"]
    for v in vessels:
        assert v.speed_kn > 0
        assert v.day_cost_pln > 0


def test_gen_faults_arrival_horizon_h_none_matches_default_behavior():
    assert gen_faults(n=20, seed=5) == gen_faults(n=20, seed=5, arrival_horizon_h=None)


def test_gen_faults_arrival_horizon_h_bounds_reported_h():
    faults = gen_faults(n=100, seed=9, arrival_horizon_h=72)
    assert all(f.reported_h <= 71 for f in faults)


# ------------------------------
#   plan_repairs
# ------------------------------


def test_plan_repairs_no_faults_returns_empty_schedule():
    schedule, cost = plan_repairs([], gen_windows(), gen_vessels())
    assert schedule == []
    assert cost == 0.0


def test_plan_repairs_no_vessels_leaves_everything_unplanned():
    faults = gen_faults(n=5, seed=1)
    windows = gen_windows(seed=1)
    schedule, cost = plan_repairs(faults, windows, vessels=[])
    assert len(schedule) == 5
    assert cost == 0.0
    assert all(row["start"] is None for row in schedule)


def test_plan_repairs_no_windows_leaves_everything_unplanned():
    faults = gen_faults(n=5, seed=1)
    schedule, cost = plan_repairs(faults, windows=[], vessels=gen_vessels())
    assert len(schedule) == 5
    assert cost == 0.0
    assert all(row["start"] is None for row in schedule)


def test_plan_repairs_impossible_weather_thresholds_leave_all_unplanned():
    faults = gen_faults(n=10, seed=3)
    windows = gen_windows(seed=3)
    vessels = gen_vessels()
    # thresholds below any generated hs_m/wind_ms => no window ever feasible
    schedule, cost = plan_repairs(faults, windows, vessels, hs_thr=0.0, wind_thr=0.0)
    assert cost == 0.0
    assert all(row["start"] is None for row in schedule)


def test_plan_repairs_single_fault_single_window_gets_scheduled():
    fault = Fault(
        fault_id="F001",
        turbine_id="T001",
        reported_h=0,
        repair_hours=4,
        priority=1,
        lat=55.0,
        lon=16.9,
    )
    window = Window(win_id="W001", start=0, end=100, hs_m=0.5, wind_ms=5.0)
    vessel = Vessel(vessel_id="V01", name="Test Vessel", teams=1, speed_kn=12.0, day_cost_pln=1000.0)

    schedule, cost = plan_repairs([fault], [window], [vessel])

    assert len(schedule) == 1
    row = schedule[0]
    assert row["start"] is not None
    assert row["end"] > row["start"]
    assert row["vessel_id"] == "V01"
    assert cost > 0
    assert row["cost_pln"] == pytest.approx(cost)


def test_plan_repairs_window_too_short_leaves_fault_unplanned():
    fault = Fault(
        fault_id="F001",
        turbine_id="T001",
        reported_h=0,
        repair_hours=16,
        priority=1,
        lat=55.0,
        lon=16.9,
    )
    # Window barely covers repair time but not the round-trip transit
    window = Window(win_id="W001", start=0, end=17, hs_m=0.5, wind_ms=5.0)
    vessel = Vessel(vessel_id="V01", name="Test Vessel", teams=1, speed_kn=12.0, day_cost_pln=1000.0)

    schedule, cost = plan_repairs([fault], [window], [vessel])

    assert schedule[0]["start"] is None
    assert cost == 0.0


def test_plan_repairs_higher_priority_wins_contended_slot():
    # Two faults at the same turbine location competing for the only
    # window/vessel slot big enough for just one of them.
    low_prio = Fault(
        fault_id="F_LOW", turbine_id="T1", reported_h=0, repair_hours=4,
        priority=3, lat=55.0, lon=16.9,
    )
    high_prio = Fault(
        fault_id="F_HIGH", turbine_id="T2", reported_h=0, repair_hours=4,
        priority=1, lat=55.0, lon=16.9,
    )
    window = Window(win_id="W001", start=0, end=10, hs_m=0.5, wind_ms=5.0)
    vessel = Vessel(vessel_id="V01", name="Only Vessel", teams=1, speed_kn=100.0, day_cost_pln=1000.0)

    schedule, _ = plan_repairs([low_prio, high_prio], [window], [vessel])
    by_id = {row["fault_id"]: row for row in schedule}

    assert by_id["F_HIGH"]["start"] is not None
    assert by_id["F_LOW"]["start"] is None


def test_plan_repairs_does_not_double_book_a_vessel():
    faults = gen_faults(n=40, seed=11)
    windows = gen_windows(horizon_days=14, seed=11)
    vessels = gen_vessels()

    schedule, _ = plan_repairs(faults, windows, vessels)

    by_vessel = {}
    for row in schedule:
        if row["start"] is None:
            continue
        by_vessel.setdefault(row["vessel_id"], []).append((row["start"], row["end"]))

    for vessel_id, intervals in by_vessel.items():
        intervals.sort()
        for (s1, e1), (s2, e2) in zip(intervals, intervals[1:]):
            assert e1 <= s2, f"Vessel {vessel_id} double-booked: {(s1, e1)} overlaps {(s2, e2)}"


def test_plan_repairs_total_cost_equals_sum_of_row_costs():
    faults = gen_faults(n=30, seed=5)
    windows = gen_windows(seed=5)
    vessels = gen_vessels()

    schedule, total_cost = plan_repairs(faults, windows, vessels)

    assert total_cost == pytest.approx(sum(row["cost_pln"] for row in schedule))
    assert total_cost >= 0


def test_plan_repairs_returns_one_row_per_fault():
    faults = gen_faults(n=37, seed=9)
    windows = gen_windows(seed=9)
    vessels = gen_vessels()

    schedule, _ = plan_repairs(faults, windows, vessels)

    assert len(schedule) == len(faults)
    assert {row["fault_id"] for row in schedule} == {f.fault_id for f in faults}


def test_plan_repairs_usage_none_default_matches_no_usage_arg():
    faults = gen_faults(n=20, seed=4)
    windows = gen_windows(seed=4)
    vessels = gen_vessels()

    sched_a, cost_a = plan_repairs(faults, windows, vessels)
    sched_b, cost_b = plan_repairs(faults, windows, vessels, usage=None)

    assert sched_a == sched_b
    assert cost_a == cost_b


def test_plan_repairs_carried_usage_blocks_reuse_of_reserved_hours():
    # plan_repairs szuka pierwszej wolnej godziny w oknie, więc rezerwacja
    # z `usage` przesuwa start za zajęte godziny (w tym samym oknie).
    vessel = Vessel(vessel_id="V01", name="Only Vessel", teams=2, speed_kn=100.0, day_cost_pln=1000.0)
    window_blocked = Window(win_id="W_BLOCKED", start=0, end=50, hs_m=0.5, wind_ms=5.0)
    fault = Fault(fault_id="F001", turbine_id="T001", reported_h=0, repair_hours=4, priority=1, lat=55.0, lon=16.9)

    usage = {"V01": [0] * 51}
    # pre-reserve hours 0-9, jak gdyby zostały zajęte poprzedniego dnia symulacji
    for h in range(0, 10):
        usage["V01"][h] = 1

    schedule, _ = plan_repairs([fault], [window_blocked], [vessel], usage=usage)

    row = schedule[0]
    assert row["start"] is not None
    assert row["start"] == 10, "plan_repairs powinien zacząć od pierwszej godziny wolnej w `usage`"


def test_plan_repairs_carried_usage_leaves_fault_unplanned_if_only_window_is_fully_reserved():
    vessel = Vessel(vessel_id="V01", name="Only Vessel", teams=1, speed_kn=100.0, day_cost_pln=1000.0)
    window = Window(win_id="W001", start=0, end=50, hs_m=0.5, wind_ms=5.0)
    fault = Fault(fault_id="F001", turbine_id="T001", reported_h=0, repair_hours=4, priority=1, lat=55.0, lon=16.9)

    usage = {"V01": [1] * 51}  # statek zajęty przez cały horyzont

    schedule, cost = plan_repairs([fault], [window], [vessel], usage=usage)

    assert schedule[0]["start"] is None
    assert cost == 0.0


def test_plan_repairs_mutates_usage_in_place():
    vessel = Vessel(vessel_id="V01", name="Only Vessel", teams=1, speed_kn=100.0, day_cost_pln=1000.0)
    window = Window(win_id="W001", start=0, end=50, hs_m=0.5, wind_ms=5.0)
    fault = Fault(fault_id="F001", turbine_id="T001", reported_h=0, repair_hours=4, priority=1, lat=55.0, lon=16.9)

    usage = {}
    schedule, _ = plan_repairs([fault], [window], [vessel], usage=usage)

    row = schedule[0]
    assert "V01" in usage
    assert all(usage["V01"][h] == 1 for h in range(row["start"], row["end"]))


def test_plan_repairs_assigned_rows_stay_within_their_window():
    faults = gen_faults(n=30, seed=13)
    windows = gen_windows(seed=13)
    vessels = gen_vessels()
    windows_by_id = {w.win_id: w for w in windows}

    schedule, _ = plan_repairs(faults, windows, vessels)

    for row in schedule:
        if row["start"] is None:
            continue
        w = windows_by_id[row["win_id"]]
        assert w.start <= row["start"]
        assert row["end"] <= w.end
        assert not math.isnan(row["cost_pln"])


# ------------------------------
#   Kolejne operacje w jednym oknie
# ------------------------------


def _seq_fault(fid, **kw):
    base = dict(fault_id=fid, turbine_id=fid, reported_h=0, repair_hours=4,
                priority=1, lat=55.0, lon=16.9)
    base.update(kw)
    return Fault(**base)


def _seq_vessel(vid, speed=30.0):
    return Vessel(vessel_id=vid, name=vid, teams=1, speed_kn=speed, day_cost_pln=1000.0)


def _rows(schedule):
    return {r["fault_id"]: r for r in schedule}


def test_vessel_starts_second_repair_after_returning_in_same_window():
    sched, _ = plan_repairs(
        [_seq_fault("A"), _seq_fault("B")], [Window("W", 0, 48, 0.5, 5.0)], [_seq_vessel("V")]
    )
    r = _rows(sched)
    assert r["A"]["start"] == 0
    assert r["B"]["start"] == r["A"]["end"]
    assert r["B"]["end"] <= 48


def test_free_vessel_is_preferred_over_waiting_for_busy_one():
    sched, _ = plan_repairs(
        [_seq_fault("A"), _seq_fault("B")], [Window("W", 0, 48, 0.5, 5.0)],
        [_seq_vessel("V1"), _seq_vessel("V2")],
    )
    assert [r["start"] for r in sched] == [0, 0]
    assert {r["vessel_id"] for r in sched} == {"V1", "V2"}


def test_operation_fills_gap_before_existing_reservation():
    usage = {"V": [0] * 49}
    for h in range(20, 30):
        usage["V"][h] = 1
    sched, _ = plan_repairs(
        [_seq_fault("A"), _seq_fault("B", repair_hours=13), _seq_fault("C")],
        [Window("W", 0, 48, 0.5, 5.0)], [_crew_vessel(2)], usage=usage,
    )
    r = _rows(sched)
    assert (r["A"]["start"], r["A"]["end"]) == (0, 6)
    assert r["B"]["start"] == 30  # 15 h nie mieści się w luce 6-20
    assert r["C"]["start"] == 6


def test_no_second_repair_when_window_has_no_room_left():
    sched, _ = plan_repairs(
        [_seq_fault("A"), _seq_fault("B")], [Window("W", 0, 11, 0.5, 5.0)], [_seq_vessel("V")]
    )
    assert sum(r["start"] is not None for r in sched) == 1


# ------------------------------
#   Dniówki i czas pracy załóg
# ------------------------------


def _crew_vessel(teams, vid="V", cost=1000.0):
    return Vessel(vessel_id=vid, name=vid, teams=teams, speed_kn=30.0, day_cost_pln=cost)


def test_two_repairs_on_one_day_are_one_day_rate():
    sched, cost = plan_repairs(
        [_seq_fault("A"), _seq_fault("B")], [Window("W", 0, 48, 0.5, 5.0)], [_crew_vessel(2)]
    )
    assert cost == 1000.0
    assert sorted(r["cost_pln"] for r in sched) == [0.0, 1000.0]


def test_operation_over_midnight_pays_two_days():
    _, cost = plan_repairs([_seq_fault("A", reported_h=22)], [Window("W", 0, 48, 0.5, 5.0)], [_crew_vessel(2)])
    assert cost == 2000.0


def test_day_already_paid_in_carried_usage_is_not_billed_again():
    usage = {"V": [1] * 6 + [0] * 43}
    _, cost = plan_repairs([_seq_fault("A")], [Window("W", 0, 48, 0.5, 5.0)], [_crew_vessel(2)], usage=usage)
    assert cost == 0.0


def test_single_team_rests_after_twelve_hours_in_any_24():
    # operacja = 1 + 4 + 1 = 6 h; dwie dają 12 h, trzecia musi poczekać do godz. 24
    faults = [_seq_fault(x) for x in "ABC"]
    sched, _ = plan_repairs(faults, [Window("W", 0, 72, 0.5, 5.0)], [_crew_vessel(1)])
    assert sorted(r["start"] for r in sched) == [0, 6, 24]


def test_two_teams_work_around_the_clock():
    faults = [_seq_fault(x) for x in "ABC"]
    sched, _ = plan_repairs(faults, [Window("W", 0, 72, 0.5, 5.0)], [_crew_vessel(2)])
    assert sorted(r["start"] for r in sched) == [0, 6, 12]


def test_single_team_cannot_take_operation_longer_than_shift():
    sched, _ = plan_repairs(
        [_seq_fault("A", repair_hours=12)], [Window("W", 0, 72, 0.5, 5.0)], [_crew_vessel(1)]
    )
    assert sched[0]["start"] is None


# ------------------------------
#   11 godzin nieprzerwanego odpoczynku (jeden zespół)
# ------------------------------


def _busy(*spans, size=72):
    hours = [0] * size
    for a, b in spans:
        hours[a:b] = [1] * (b - a)
    return {"V": hours}


@pytest.mark.parametrize("busy, reported_h, expected_start", [
    ((0, 6), 12, 17),   # po 6 h przerwy to nie odpoczynek: czekamy, aż minie 11 h
    ((0, 6), 7, 7),     # krótka przerwa w obrębie 13-godzinnej zmiany jest dozwolona
    ((12, 18), 0, 5),   # operacja przed istniejącą rezerwacją też musi mieścić się w zmianie
])
def test_single_team_gets_eleven_hours_of_uninterrupted_rest(busy, reported_h, expected_start):
    sched, _ = plan_repairs(
        [_seq_fault("A", reported_h=reported_h)], [Window("W", 0, 72, 0.5, 5.0)], [_crew_vessel(1)],
        usage=_busy(busy),
    )
    assert sched[0]["start"] == expected_start


def test_two_teams_are_not_bound_by_single_crew_rest():
    sched, _ = plan_repairs(
        [_seq_fault("A", reported_h=12)], [Window("W", 0, 72, 0.5, 5.0)], [_crew_vessel(2)], usage=_busy((0, 6))
    )
    assert sched[0]["start"] == 12


def assert_crew_rest(schedule, vessels):
    """Jeden zespół: praca bez 11-godzinnej przerwy trwa od początku do końca najwyżej 13 h."""
    for v in vessels:
        if v.teams > 1:
            busy = [h for r in schedule if r["start"] is not None and r["vessel_id"] == v.vessel_id
                    for h in range(r["start"], r["end"])]
            for week in {h // 168 for h in busy}:
                assert sum(h // 168 == week for h in busy) <= 48 * v.teams, (v.vessel_id, week)
            continue
        spans = sorted((r["start"], r["end"]) for r in schedule if r["start"] is not None and r["vessel_id"] == v.vessel_id)
        first = last = None
        for a, b in spans:
            if first is None or a - last >= 11:
                first = a
            last = b
            assert last - first <= 13, spans
        busy = {h for a, b in spans for h in range(a, b)}
        for week in {h // 168 for h in busy}:
            hours = range(week * 168, week * 168 + 168)
            assert sum(h in busy for h in hours) <= 48, spans
            free = "".join("x" if h in busy else "." for h in hours)
            assert max(map(len, free.split("x"))) >= 35, spans


@pytest.mark.parametrize("seed", range(5))
def test_real_plans_keep_crew_rest(seed):
    vessels = gen_vessels()
    sched, _ = plan_repairs(gen_faults(n=60, seed=seed), gen_windows(14, seed=seed), vessels)
    assert_crew_rest(sched, vessels)


# ------------------------------
#   Tydzień załogi: 48 h pracy i 35 h wolnego (jeden zespół)
# ------------------------------

# operacja = 1 + 4 + 1 = 6 h; wąskie okna co 30 h nie zostawiają 35 h przerwy
SPREAD_WINDOWS = [Window(f"W{i}", h, h + 6, 0.5, 5.0) for i, h in enumerate((0, 30, 60, 90, 120, 144))]


def test_single_team_works_at_most_48_hours_a_week():
    faults = [_seq_fault(f"F{i}") for i in range(9)]
    sched, _ = plan_repairs(faults, [Window("W", 0, 336, 0.5, 5.0)], [_crew_vessel(1)])
    starts = sorted(r["start"] for r in sched)
    assert starts[7] < 168 and starts[8] == 168


def test_single_team_keeps_35_free_hours_every_week():
    usage = {"V": [1 if h < 114 and h % 36 < 6 else 0 for h in range(337)]}
    sched, _ = plan_repairs(
        [_seq_fault("A", reported_h=140)], [Window("W", 0, 336, 0.5, 5.0)], [_crew_vessel(1)], usage=usage
    )
    assert sched[0]["start"] == 149


def test_spread_work_leaves_one_repair_out_for_the_weekly_rest():
    faults = [_seq_fault(f"F{i}") for i in range(6)]
    sched, _ = plan_repairs(faults, SPREAD_WINDOWS, [_crew_vessel(1)])
    assert sum(r["start"] is not None for r in sched) == 5


def test_two_teams_work_at_most_96_hours_a_week():
    faults = [_seq_fault(f"F{i}") for i in range(17)]
    sched, _ = plan_repairs(faults, [Window("W", 0, 336, 0.5, 5.0)], [_crew_vessel(2)])
    starts = sorted(r["start"] for r in sched)
    assert starts[15] == 90 and starts[16] == 168


@pytest.mark.parametrize("seed", range(3))
def test_month_long_plans_keep_weekly_rest(seed):
    vessels = gen_vessels()
    faults = gen_faults(n=80, seed=seed, arrival_horizon_h=720)
    sched, _ = plan_repairs(faults, gen_windows(30, seed=seed), vessels)
    assert_crew_rest(sched, vessels)


# ---------- pogoda losowa: progi muszą mieć znaczenie także po podniesieniu ----------


def _open_hours(windows):
    return {h for w in windows for h in range(w.start, w.end)}


@pytest.mark.parametrize("raised", [{"hs_thr": 2.0}, {"wind_thr": 18.0}])
@pytest.mark.parametrize("seed", [1, 7, 42])
def test_raising_a_threshold_adds_weather_window_hours(seed, raised):
    default = _open_hours(gen_windows(14, seed=seed))
    looser = _open_hours(gen_windows(14, seed=seed, **raised))
    assert default < looser


@pytest.mark.parametrize("seed", [1, 7, 42])
def test_windows_never_overlap_touch_or_break_the_thresholds(seed):
    for hs, wind in ((1.0, 8.0), (1.5, 15.0), (2.0, 18.0), (3.0, 20.0)):
        windows = gen_windows(14, seed=seed, hs_thr=hs, wind_thr=wind)
        assert all(w.hs_m <= hs and w.wind_ms <= wind and w.start < w.end <= 14 * 24 for w in windows)
        # sąsiednie dobre godziny to jedno okno, inaczej operacja nie mogłaby przez nie przejść
        assert all(a.end < b.start for a, b in zip(windows, windows[1:]))


def test_default_thresholds_give_the_same_windows_as_before():
    assert [(w.start, w.end) for w in gen_windows(14)][:6] == [
        (26, 41), (54, 70), (104, 146), (152, 165), (171, 214), (237, 271)]
