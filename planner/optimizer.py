"""Optymalny (dowiedziony/near-optimal) planer napraw - alternatywa dla
zachłannej heurystyki `plan_repairs`.

Modeluje ten sam problem jako MIP (PuLP + CBC) i pozwala porównać, ile
heurystyka "traci" względem prawdziwego optimum - w kosztach oraz w liczbie
nieobsłużonych (ważonych priorytetem) usterek.
"""

import logging
import math
import tempfile
import time
import warnings
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import pulp

from planner.plan import (
    REST_HOURS,
    WEEK_HOURS,
    WEEK_REST_HOURS,
    WEEK_WORK_HOURS,
    Fault,
    Vessel,
    Window,
    bill_days,
    daily_hour_limit,
    feasible,
    haversine,
    lost_energy_mwh,
    plan_repairs,
    transit_time_km,
    weekly_hour_limit,
)

# PULP_CBC_CMD is deprecated in favor of COIN_CMD + the `pulp[cbc]` extra, but
# that extra pulls in a ~150MB separate "cbcbox" package. PULP_CBC_CMD already
# ships a small bundled CBC binary inside pulp itself (pulp/solverdir/cbc/...),
# which is what we want for a lightweight, easily-packaged dependency - so we
# deliberately keep using it and just silence the cosmetic deprecation notice.
warnings.filterwarnings(
    "ignore", message="PULP_CBC_CMD is deprecated", category=DeprecationWarning
)

logger = logging.getLogger("offshore_app")

# Limity bezpieczne dla demo na żywo - solver MIP nie może zawiesić UI.
SOLVER_MAX_FAULTS = 40
SOLVER_TIME_LIMIT_S = 8.0
# Co ile godzin solver może rozpocząć operację w oknie. 1 h daje za duży model
# na limit czasu, 4 h gubi naprawy; starty heurystyki dochodzą osobno.
SOLVER_START_STEP_H = 2
# Powyżej tylu kandydatów CBC nie zdąży w limicie poprawić planu, licząc cały
# model naraz, więc poprawia plan heurystyki częściami.
SOLVER_WHOLE_MODEL_MAX = 4000

_URGENCY_WEIGHT = {1: 3, 2: 2, 3: 1}


def _urgency_weight(priority: int) -> float:
    return _URGENCY_WEIGHT.get(priority, 1)


def unassigned_weighted_count(faults: List[Fault], schedule: List[Dict]) -> float:
    """Suma wag urgencji usterek, które w danym harmonogramie są niezaplanowane."""
    weight_by_id = {f.fault_id: _urgency_weight(f.priority) for f in faults}
    total = 0.0
    for row in schedule:
        if row["start"] is None:
            total += weight_by_id.get(row["fault_id"], 0)
    return total


def _build_candidates(
    faults: List[Fault],
    windows: List[Window],
    vessels: List[Vessel],
    hs_thr: float,
    wind_thr: float,
    port_lat: float,
    port_lon: float,
    step_h: int = SOLVER_START_STEP_H,
) -> List[Dict]:
    """Generuje wykonalne czwórki (usterka, okno, statek, godzina startu co `step_h`).

    Ta sama arytmetyka co wnętrze pętli `plan_repairs` (transit/repair/cost),
    ale bez early-exit - MIP potrzebuje całego zbioru kandydatów, nie tylko
    pierwszego dopasowania.
    """
    candidates: List[Dict] = []
    for f in faults:
        distance_km = haversine(port_lat, port_lon, f.lat, f.lon)
        for w in windows:
            if not feasible(w, hs_thr, wind_thr):
                continue
            for v in vessels:
                transit_h = transit_time_km(distance_km, v.speed_kn)
                transit_h_int = math.ceil(transit_h)
                repair_h_int = int(f.repair_hours)
                operation_h = transit_h_int + repair_h_int + transit_h_int

                if operation_h > daily_hour_limit(v) and daily_hour_limit(v) < 24:
                    continue
                first = max(w.start, f.reported_h)

                for start in range(first, w.end - operation_h + 1, step_h):
                    candidates.append(
                        {
                            "fault_id": f.fault_id,
                            "turbine_id": f.turbine_id,
                            "priority": f.priority,
                            "start": start,
                            "end": start + operation_h,
                            "vessel_id": v.vessel_id,
                            "vessel_name": v.name,
                            "cost_pln": 0.0,
                            "distance_km": round(distance_km, 2),
                            "transit_h": round(transit_h, 2),
                            "win_id": w.win_id,
                        }
                    )
    return candidates


def _add_rest_constraints(prob: "pulp.LpProblem", vid: str, busy: Dict) -> None:
    """Dwie zajęte godziny odległe o więcej niż zmiana wymagają między nimi
    bloku `REST_HOURS` wolnych godzin. Wystarczą pary do 23 h: w dłuższym
    ciągu pracy bez przerwy zawsze taka para występuje.
    """
    shift = 24 - REST_HOURS
    rest = {}  # t -> 1, gdy [t, t + REST_HOURS) jest wolne (ciągła wystarczy, bo b są 0/1)
    for t in range(min(busy) + 1, max(busy) - REST_HOURS + 1):
        rest[t] = prob.add_variable(f"r_{vid}_{t}", lowBound=0, upBound=1)
        for h in range(t, t + REST_HOURS):
            if h in busy:
                prob += rest[t] + busy[h] <= 1
    for first in busy:
        for last in range(first + shift, first + 24):
            if last in busy:
                between = pulp.lpSum(rest[t] for t in range(first + 1, last - REST_HOURS + 1) if t in rest)
                prob += busy[first] + busy[last] <= 1 + between


def _add_week_constraints(prob: "pulp.LpProblem", vid: str, busy: Dict) -> None:
    """W każdym tygodniu najwyżej `WEEK_WORK_HOURS` pracy i przynajmniej jeden
    wolny blok `WEEK_REST_HOURS` godzin.
    """
    for week in sorted({h // WEEK_HOURS for h in busy}):
        first = week * WEEK_HOURS
        hours = [h for h in range(first, first + WEEK_HOURS) if h in busy]
        if len(hours) > WEEK_WORK_HOURS:
            prob += pulp.lpSum(busy[h] for h in hours) <= WEEK_WORK_HOURS
        blocks = [range(t, t + WEEK_REST_HOURS) for t in range(first, first + WEEK_HOURS - WEEK_REST_HOURS + 1)]
        if any(not any(h in busy for h in block) for block in blocks):
            continue  # jest blok, w którym i tak nie da się pracować
        free = []
        for block in blocks:
            z = prob.add_variable(f"w_{vid}_{block.start}", lowBound=0, upBound=1)
            for h in block:
                if h in busy:
                    prob += z + busy[h] <= 1
            free.append(z)
        prob += pulp.lpSum(free) >= 1


def _improve_by_parts(
    prob: "pulp.LpProblem",
    x: Dict,
    candidates: List[Dict],
    vessels: List[Vessel],
    start: List[int],
    objective: Callable[[List[int]], float],
    deadline: float,
    part_limit_s: float,
) -> List[int]:
    """Zaczyna od planu `start` i po kolei zwalnia część decyzji (dwa statki,
    potem jeden tydzień), resztę trzymając bez zmian. Kończy po `deadline`
    albo gdy żadna część nie daje już poprawy.
    """
    parts = [
        [c["vessel_id"] != v.vessel_id for c in candidates] for v in vessels
    ] + [
        [c["start"] // WEEK_HOURS == week for c in candidates]
        for week in sorted({c["start"] // WEEK_HOURS for c in candidates})
    ]
    parts = [free for free in parts if any(free)]
    best, without_gain, turn = list(start), 0, 0
    while without_gain < len(parts) and time.perf_counter() < deadline:
        kept = set(best)
        for i, free in enumerate(parts[turn % len(parts)]):
            x[i].lowBound, x[i].upBound = (0, 1) if free else (int(i in kept),) * 2
        prob.solve(pulp.PULP_CBC_CMD(msg=False, timeLimit=part_limit_s))
        turn += 1
        without_gain += 1
        if prob.sol_status in (pulp.LpSolutionOptimal, pulp.LpSolutionIntegerFeasible):
            found = [i for i in x if (pulp.value(x[i]) or 0) > 0.5]
            if objective(found) < objective(best) - 1e-6:
                best, without_gain = found, 0
    return best


def solve_optimal_schedule(
    faults: List[Fault],
    windows: List[Window],
    vessels: List[Vessel],
    hs_thr: float = 1.5,
    wind_thr: float = 15.0,
    port_lat: float = 54.580,
    port_lon: float = 16.860,
    time_limit_s: float = SOLVER_TIME_LIMIT_S,
    *,
    energy_price_pln_mwh: float = 0.0,
    horizon_h: Optional[int] = None,
    wind: Optional[Sequence[float]] = None,
) -> Tuple[List[Dict], float, Dict]:
    """Liczy (near-)optymalny harmonogram tego samego problemu co `plan_repairs`.

    Optimum dotyczy startów co `SOLVER_START_STEP_H` godzin (plus starty
    heurystyki); wynik nigdy nie jest gorszy od heurystyki.

    Zwraca (schedule, total_cost, meta) - `schedule` ma identyczny format
    wierszy co `plan_repairs`, więc `viz/gantt.py::gantt_chart` i istniejące
    renderowanie tabeli działają na nim bez zmian.

    `meta["status"]` to jedno z: "optimal" (dowiedzione optimum),
    "time_limit" (najlepsze znalezione w limicie czasu, optimum niedowiedzione),
    "infeasible", "no_candidates".

    Cel: najpierw jak najwięcej (ważonych pilnością) napraw, a przy równym
    zasięgu najmniejszy koszt serwisu plus wartość utraconej energii. Przy cenie
    0 liczy się sam koszt. `horizon_h` (domyślnie koniec ostatniego okna) i
    `wind` mają to samo znaczenie co w `lost_energy_mwh`.
    """
    t0 = time.perf_counter()
    candidates = _build_candidates(
        faults, windows, vessels, hs_thr, wind_thr, port_lat, port_lon
    )

    def _unassigned_rows(assigned_ids: set) -> List[Dict]:
        rows = []
        for f in faults:
            if f.fault_id in assigned_ids:
                continue
            distance_km = haversine(port_lat, port_lon, f.lat, f.lon)
            rows.append(
                {
                    "fault_id": f.fault_id,
                    "turbine_id": f.turbine_id,
                    "start": None,
                    "end": None,
                    "vessel_id": None,
                    "vessel_name": None,
                    "cost_pln": 0.0,
                    "priority": f.priority,
                    "distance_km": round(distance_km, 2),
                    "transit_h": None,
                    "win_id": None,
                    "note": "niezaplanowane (brak okna/zasobu)",
                }
            )
        return rows

    if not candidates:
        schedule = _unassigned_rows(assigned_ids=set())
        meta = {
            "status": "no_candidates",
            "runtime_s": time.perf_counter() - t0,
            "objective_value": None,
            "unassigned_weighted": unassigned_weighted_count(faults, schedule),
            "num_candidates": 0,
            "num_faults": len(faults),
            "num_vessels": len(vessels),
            "time_limit_s": time_limit_s,
            "big_m": 0.0,
        }
        return schedule, 0.0, meta

    # Plan heurystyki jako dodatkowe kandydaty i zabezpieczenie po limicie czasu.
    heuristic, _ = plan_repairs(
        faults, windows, vessels, hs_thr=hs_thr, wind_thr=wind_thr,
        port_lat=port_lat, port_lon=port_lon,
    )
    index = {(c["fault_id"], c["vessel_id"], c["start"]): i for i, c in enumerate(candidates)}
    hint: List[int] = []
    for row in heuristic:
        if row["start"] is None:
            continue
        key = (row["fault_id"], row["vessel_id"], row["start"])
        if key not in index:
            index[key] = len(candidates)
            candidates.append(dict(row))
        hint.append(index[key])

    if horizon_h is None:
        horizon_h = max(w.end for w in windows)
    faults_by_id = {f.fault_id: f for f in faults}

    def _value(c: Dict) -> float:
        """Minus wartość energii, którą kandydat ratuje względem braku naprawy.
        Koszt statku liczą osobne zmienne dzień-statek."""
        if not energy_price_pln_mwh:
            return 0.0
        f = faults_by_id[c["fault_id"]]
        saved = lost_energy_mwh(f, None, horizon_h, wind) - lost_energy_mwh(f, c, horizon_h, wind)
        return -energy_price_pln_mwh * saved

    values = [_value(c) for c in candidates]
    # Jedna naprawa na usterkę, więc suma największych |wartości| po usterkach
    # wystarcza, by jedna dodatkowa naprawa zawsze przeważyła pieniądze.
    largest: Dict[str, float] = {}
    for c, v in zip(candidates, values):
        largest[c["fault_id"]] = max(largest.get(c["fault_id"], 0.0), abs(v))
    rate = {v.vessel_id: v.day_cost_pln for v in vessels}

    def _days(c: Dict):
        return {(c["vessel_id"], d) for d in range(c["start"] // 24, (c["end"] - 1) // 24 + 1)}

    all_days = set().union(*(_days(c) for c in candidates))
    big_m = 2 * sum(largest.values()) + sum(rate[v] for v, _ in all_days) + 1

    prob = pulp.LpProblem("offshore_repair_scheduling", pulp.LpMinimize)
    x = {i: prob.add_variable(f"x_{i}", cat="Binary") for i in range(len(candidates))}

    candidates_by_fault: Dict[str, List[int]] = {}
    for i, c in enumerate(candidates):
        candidates_by_fault.setdefault(c["fault_id"], []).append(i)

    for f in faults:
        idxs = candidates_by_fault.get(f.fault_id, [])
        if idxs:
            prob += pulp.lpSum(x[i] for i in idxs) <= 1

    # Ograniczenie zajętości statku: godzinowe, analogicznie do `usage` w
    # plan_repairs, żeby uniknąć O(kandydaci^2) ograniczeń parami. Zajęta godzina
    # wymaga opłaconego dnia (y), a jeden zespół ma limit godzin w każdych 24 h
    # i przerwę co najmniej REST_HOURS między zmianami oraz reguły tygodniowe.
    by_vessel_hour: Dict[Tuple[str, int], List[int]] = {}
    for i, c in enumerate(candidates):
        for h in range(c["start"], c["end"]):
            by_vessel_hour.setdefault((c["vessel_id"], h), []).append(i)
    y = {d: prob.add_variable(f"d_{d[0]}_{d[1]}", cat="Binary") for d in sorted(all_days)}
    limits = {v.vessel_id: daily_hour_limit(v) for v in vessels}
    busy = {}
    for (vid, h), idxs in by_vessel_hour.items():
        if limits[vid] < 24:
            # zmienna "statek zajęty w godzinie h" skraca ograniczenia 24-godzinne
            b = prob.add_variable(f"b_{vid}_{h}", lowBound=0, upBound=1)
            prob += pulp.lpSum(x[i] for i in idxs) == b
            busy[(vid, h)] = b
            prob += b <= y[(vid, h // 24)]
        else:
            prob += pulp.lpSum(x[i] for i in idxs) <= y[(vid, h // 24)]
    for vid, limit in limits.items():
        hours = sorted(h for v, h in busy if v == vid)
        for s in range(hours[0], max(hours[0], hours[-1] - 23) + 1) if hours else []:
            window = [busy[(vid, h)] for h in range(s, s + 24) if (vid, h) in busy]
            if len(window) > limit:
                prob += pulp.lpSum(window) <= limit
        if limit < 24 and hours:
            crew = {h: busy[(vid, h)] for h in hours}
            _add_rest_constraints(prob, vid, crew)
            _add_week_constraints(prob, vid, crew)

    # Dwa zespoły: tylko suma godzin statku w tygodniu.
    for v in vessels:
        if limits[v.vessel_id] < 24:
            continue
        by_week: Dict[int, List] = {}
        for i, c in enumerate(candidates):
            if c["vessel_id"] != v.vessel_id:
                continue
            for week in range(c["start"] // WEEK_HOURS, (c["end"] - 1) // WEEK_HOURS + 1):
                hours = min(c["end"], (week + 1) * WEEK_HOURS) - max(c["start"], week * WEEK_HOURS)
                by_week.setdefault(week, []).append(hours * x[i])
        for terms in by_week.values():
            prob += pulp.lpSum(terms) <= weekly_hour_limit(v)

    cost_term = pulp.lpSum(values[i] * x[i] for i in range(len(candidates)))
    urgency_term = pulp.lpSum(
        big_m * _urgency_weight(candidates[i]["priority"]) * x[i]
        for i in range(len(candidates))
    )
    prob += cost_term + pulp.lpSum(rate[d[0]] * y[d] for d in y) - urgency_term

    def _objective(idxs: List[int]) -> float:
        days = set().union(*(_days(candidates[i]) for i in idxs)) if idxs else set()
        return sum(rate[v] for v, _ in days) + sum(
            values[i] - big_m * _urgency_weight(candidates[i]["priority"]) for i in idxs
        )

    try:
        if len(candidates) > SOLVER_WHOLE_MODEL_MAX:
            chosen = _improve_by_parts(
                prob, x, candidates, vessels, hint, _objective,
                deadline=t0 + time_limit_s, part_limit_s=time_limit_s / 4,
            )
            status = "time_limit"
        else:
            with tempfile.TemporaryDirectory() as tmp_dir:
                log_path = str(Path(tmp_dir) / "cbc.log")
                prob.solve(pulp.PULP_CBC_CMD(msg=False, timeLimit=time_limit_s, logPath=log_path))
                log_text = ""
                try:
                    log_text = Path(log_path).read_text(encoding="utf-8", errors="ignore")
                except Exception:
                    logger.exception("Nie udało się odczytać logu solvera CBC")

            if "Stopped on time limit" in log_text:
                status = "time_limit"
            elif "Optimal solution found" in log_text:
                status = "optimal"
            else:
                # nieznana/nierozstrzygnięta treść logu - nie okłamuj jury statusem "optimal"
                status = "time_limit"

            # Bez rozwiązania całkowitoliczbowego wartości zmiennych nie tworzą planu.
            solved = prob.sol_status in (pulp.LpSolutionOptimal, pulp.LpSolutionIntegerFeasible)
            chosen = [i for i in x if solved and (pulp.value(x[i]) or 0) > 0.5]
            if not solved or _objective(hint) < _objective(chosen) - 1e-6:
                chosen, status = hint, "time_limit"
    except Exception:
        logger.exception("Solver PuLP/CBC nie powiódł się")
        schedule = _unassigned_rows(assigned_ids=set())
        meta = {
            "status": "infeasible",
            "runtime_s": time.perf_counter() - t0,
            "objective_value": None,
            "unassigned_weighted": unassigned_weighted_count(faults, schedule),
            "num_candidates": len(candidates),
            "num_faults": len(faults),
            "num_vessels": len(vessels),
            "time_limit_s": time_limit_s,
            "big_m": big_m,
        }
        return schedule, 0.0, meta

    assigned_ids = {candidates[i]["fault_id"] for i in chosen}

    schedule_rows = []
    for i in chosen:
        c = candidates[i]
        row = {k: v for k, v in c.items() if k != "priority"}
        row["priority"] = c["priority"]
        schedule_rows.append(row)
    total_cost = bill_days(schedule_rows, vessels, set())

    schedule_rows.extend(_unassigned_rows(assigned_ids))

    meta = {
        "status": status,
        "runtime_s": time.perf_counter() - t0,
        "objective_value": _objective(chosen),
        "unassigned_weighted": unassigned_weighted_count(faults, schedule_rows),
        "num_candidates": len(candidates),
        "num_faults": len(faults),
        "num_vessels": len(vessels),
        "time_limit_s": time_limit_s,
        "big_m": big_m,
    }
    return schedule_rows, total_cost, meta
