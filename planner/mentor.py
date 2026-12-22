"""Logika trybu Mentor: wyjaśnianie niepowodzeń planu i eksperymenty „co jeśli”.

Moduł nie zależy od Streamlit, więc da się go testować i używać poza
interfejsem. Wyjaśnienia powstają z tych samych reguł co plan (`planner.plan`),
a eksperymenty naprawdę przeliczają plan, więc odpowiedzi nie są zgadywane.
"""
import math
from typing import Callable, Dict, List, Optional, Sequence, Tuple

from planner.plan import (
    DEFAULT_ENERGY_PRICE_PLN_MWH,
    Fault,
    Vessel,
    Window,
    daily_hour_limit,
    feasible,
    gen_vessels,
    haversine,
    plan_repairs,
    total_lost_energy_mwh,
    transit_time_km,
)

PORT_LAT = 54.580
PORT_LON = 16.860

# klucz -> opis eksperymentu pokazywany uczniowi
EXPERIMENTS: Dict[str, str] = {
    "loose_hs": "Podnieś próg Hs o 0,5 m (łagodniejsze wymagania dla fali)",
    "strict_hs": "Obniż próg Hs o 0,5 m (bezpieczniejsza praca)",
    "loose_wind": "Podnieś próg wiatru o 3 m/s",
    "extra_vessel": "Dodaj jeden statek serwisowy do floty",
}


def _operation_hours(fault: Fault, vessel: Vessel) -> float:
    dist = haversine(PORT_LAT, PORT_LON, fault.lat, fault.lon)
    transit = transit_time_km(dist, vessel.speed_kn)
    if math.isinf(transit):
        return math.inf
    return 2 * math.ceil(transit) + int(fault.repair_hours)


def diagnose_unplanned(
    fault: Fault,
    windows: Sequence[Window],
    vessels: Sequence[Vessel],
    hs_thr: float,
    wind_thr: float,
) -> Tuple[str, str]:
    """Zwraca (kod, wyjaśnienie) dla usterki, której plan nie obsłużył."""
    if not vessels:
        return "NO_VESSEL", "Flota jest pusta, więc nie ma czym dopłynąć do turbiny."
    good = [w for w in windows if feasible(w, hs_thr, wind_thr)]
    if not good:
        return (
            "NO_WINDOW",
            f"W całym horyzoncie nie ma okna pogodowego z Hs ≤ {hs_thr:g} m i wiatrem "
            f"≤ {wind_thr:g} m/s. Rozważ łagodniejsze progi albo inny okres.",
        )
    crews = [
        v for v in vessels
        if daily_hour_limit(v) >= 24 or _operation_hours(fault, v) <= daily_hour_limit(v)
    ]
    if not crews:
        shortest = min(_operation_hours(fault, v) for v in vessels)
        longest_shift = max(daily_hour_limit(v) for v in vessels)
        return (
            "CREW_LIMIT",
            f"Operacja trwa ok. {shortest:.0f} h, a załoga może pracować najwyżej "
            f"{longest_shift} h na dobę. Potrzebny statek z dwoma zespołami.",
        )
    op_h = min(_operation_hours(fault, v) for v in crews)
    usable = [w for w in good if max(w.start, fault.reported_h) + op_h <= w.end]
    if usable:
        return (
            "BUSY",
            f"Okno pogodowe by wystarczyło (operacja trwa ok. {op_h:.0f} h), ale statki były "
            "zajęte ważniejszymi lub wcześniej obsłużonymi usterkami albo załogi musiały "
            "odpocząć. Pomoże dodatkowy statek.",
        )
    if all(w.end <= fault.reported_h for w in good):
        return (
            "AFTER_WINDOWS",
            f"Usterka zgłoszona w {fault.reported_h}. godzinie, po zakończeniu ostatniego "
            "dobrego okna pogodowego. W tym horyzoncie nie ma już szansy na naprawę.",
        )
    longest = max(w.end - max(w.start, fault.reported_h) for w in good if w.end > fault.reported_h)
    return (
        "TOO_SHORT",
        f"Operacja (dojazd, naprawa {fault.repair_hours} h i powrót) trwa ok. {op_h:.0f} h, "
        f"a najdłuższe dostępne okno ma {longest} h. Statek nie zdąży wrócić przed pogorszeniem pogody.",
    )


def summarize_reasons(diagnoses: List[Tuple[str, str]]) -> Dict[str, int]:
    """Zlicza kody przyczyn: {kod: liczba}."""
    counts: Dict[str, int] = {}
    for code, _ in diagnoses:
        counts[code] = counts.get(code, 0) + 1
    return counts


def _run(faults, windows, vessels, hs_thr, wind_thr, horizon_h, wind, price) -> Dict:
    schedule, cost = plan_repairs(faults, windows, vessels, hs_thr=hs_thr, wind_thr=wind_thr)
    planned = sum(1 for r in schedule if r["start"] is not None)
    lost_mwh = total_lost_energy_mwh(faults, schedule, horizon_h, wind)
    return {
        "planned": planned,
        "unplanned": len(schedule) - planned,
        "cost": cost,
        "lost_mwh": lost_mwh,
        "lost_pln": lost_mwh * price,
    }


def run_experiment(
    key: str,
    faults: List[Fault],
    windows_for: Callable[[float, float], List[Window]],
    vessels: List[Vessel],
    hs_thr: float,
    wind_thr: float,
    horizon_h: int,
    *,
    wind: Optional[Sequence[float]] = None,
    energy_price: float = DEFAULT_ENERGY_PRICE_PLN_MWH,
) -> Dict:
    """Przelicza plan przed i po zmianie jednego parametru.

    `windows_for(hs, wind)` zwraca okna dla progów: przy realnej pogodzie okna
    zależą od progów, przy syntetycznej nie.
    """
    label = EXPERIMENTS[key]  # KeyError dla nieznanego eksperymentu
    hs2, wind2, vessels2 = hs_thr, wind_thr, vessels
    if key == "loose_hs":
        hs2 = hs_thr + 0.5
    elif key == "strict_hs":
        hs2 = max(hs_thr - 0.5, 0.1)
    elif key == "loose_wind":
        wind2 = wind_thr + 3.0
    elif key == "extra_vessel":
        vessels2 = gen_vessels(count=len(vessels) + 1)
    before = _run(faults, windows_for(hs_thr, wind_thr), vessels, hs_thr, wind_thr, horizon_h, wind, energy_price)
    after = _run(faults, windows_for(hs2, wind2), vessels2, hs2, wind2, horizon_h, wind, energy_price)
    return {"label": label, "before": before, "after": after}
