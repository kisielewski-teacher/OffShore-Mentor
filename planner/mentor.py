"""Logika trybu Mentor: wyjaśnianie niepowodzeń planu i eksperymenty „co jeśli”.

Moduł nie zależy od Streamlit, więc da się go testować i używać poza
interfejsem. Wyjaśnienia powstają z tych samych reguł co plan (`planner.plan`),
a eksperymenty naprawdę przeliczają plan, więc odpowiedzi nie są zgadywane.
"""
import math
from dataclasses import dataclass
from functools import lru_cache
from typing import Callable, Dict, List, Optional, Sequence, Tuple

from planner.formatting import pl_g, pl_number
from planner.plan import (
    DEFAULT_ENERGY_PRICE_PLN_MWH,
    Fault,
    Vessel,
    Window,
    daily_hour_limit,
    feasible,
    gen_faults,
    gen_vessels,
    gen_windows,
    haversine,
    plan_repairs,
    synthetic_wind,
    total_lost_energy_mwh,
    transit_time_km,
)
from planner.weather import available_scenarios, load_weather, wind_from_weather, windows_from_weather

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
            f"W całym horyzoncie nie ma okna pogodowego z Hs ≤ {pl_g(hs_thr)} m i wiatrem "
            f"≤ {pl_g(wind_thr)} m/s. Rozważ łagodniejsze progi albo inny okres.",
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


# ------------------------------
#   Zadania z celem: wybór floty
# ------------------------------

# Każde zadanie ma stały scenariusz (40 usterek, 14 dni, progi i cena jak niżej),
# żeby wynik zależał tylko od wybranej floty, a nie od suwaków.
TASK_FAULTS = 40
TASK_DAYS = 14
TASK_HS_M = 1.5
TASK_WIND_MS = 15.0
FLEET_MAX_PER_TYPE = 2


@dataclass(frozen=True)
class Task:
    key: str
    title: str
    story: str
    weather: Optional[str]  # None = pogoda losowa, inaczej miesiąc z danych
    min_planned: int
    max_rent_pln: int
    hint: str


TASKS: Tuple[Task, ...] = (
    Task(
        "start", "1. Rozruch: oszczędny armator",
        "Pogoda losowa. Zarząd chce więcej napraw niż dziś, ale pilnuje wydatków na statki.",
        None, 30, 1_450_000,
        "Porównaj stawki dobowe: dwa tańsze statki mogą zrobić więcej niż jeden szybki i drogi.",
    ),
    Task(
        "lipiec", "2. Lipiec: dobra pogoda, mało rąk do pracy",
        "Lipiec 2024, morze spokojne. Napraw wszystko, nie przepłacając.",
        "Lipiec 2024", 40, 1_600_000,
        "Przy dobrej pogodzie ograniczeniem jest czas pracy załóg. Statek z dwoma zespołami pracuje dwa razy więcej.",
    ),
    Task(
        "styczen", "3. Styczeń: sztormy i mało okien",
        "Styczeń 2024. Okien pogodowych jest mało, więc trzeba je dobrze wykorzystać.",
        "Styczeń 2024", 38, 1_850_000,
        "Gdy okien jest mało, liczy się liczba statków, które mogą pracować jednocześnie, ale za każdy się płaci.",
    ),
)


@lru_cache(maxsize=None)
def _task_weather(month: Optional[str]) -> Tuple[List[Window], List[float]]:
    if month is None:
        windows = gen_windows(horizon_days=TASK_DAYS)
        return windows, synthetic_wind(windows, TASK_DAYS * 24)
    data = load_weather()
    start = available_scenarios(data)[month]
    return (
        windows_from_weather(data, start, TASK_DAYS, TASK_HS_M, TASK_WIND_MS),
        wind_from_weather(data, start, TASK_DAYS),
    )


def task_fleet(counts: Sequence[int]) -> List[Vessel]:
    """Flota z podanej liczby statków każdego typu (kolejność jak `gen_vessels()`)."""
    types = len(gen_vessels())
    if len(counts) != types or any(not 0 <= n <= FLEET_MAX_PER_TYPE for n in counts):
        raise ValueError(f"Potrzebne {types} liczby od 0 do {FLEET_MAX_PER_TYPE}, jest {tuple(counts)}")
    pool = gen_vessels(count=types * FLEET_MAX_PER_TYPE)
    return [v for i, v in enumerate(pool) if i // types < counts[i % types]]


def evaluate_task(task: Task, counts: Sequence[int]) -> Dict:
    """Plan heurystyki dla wybranej floty i ocena celów zadania."""
    windows, wind = _task_weather(task.weather)
    faults = gen_faults(n=TASK_FAULTS)
    result = _run(
        faults, windows, task_fleet(counts), TASK_HS_M, TASK_WIND_MS,
        TASK_DAYS * 24, wind, DEFAULT_ENERGY_PRICE_PLN_MWH,
    )
    goals = [
        (f"co najmniej {task.min_planned} z {TASK_FAULTS} napraw", result["planned"] >= task.min_planned),
        (f"statki za najwyżej {pl_number(task.max_rent_pln)} PLN", result["cost"] <= task.max_rent_pln),
    ]
    return {
        "planned": result["planned"],
        "rent": result["cost"],
        "total": result["cost"] + result["lost_pln"],
        "goals": goals,
        "passed": all(ok for _, ok in goals),
    }


# ------------------------------
#   Quiz: heurystyka i solver
# ------------------------------


@dataclass(frozen=True)
class Question:
    text: str
    options: Tuple[str, ...]
    correct: int
    explanation: str


QUIZ: Tuple[Question, ...] = (
    Question(
        "Dlaczego plan heurystyki zachłannej bywa gorszy od planu solvera?",
        (
            "Bo heurystyka nie zna prognozy pogody",
            "Bo układa naprawy po kolei i nie cofa raz podjętej decyzji",
            "Bo heurystyka źle liczy odległości",
        ),
        1,
        "Obie metody korzystają z tych samych danych. Heurystyka przydziela usterkę i już do niej nie wraca, "
        "a solver porównuje wiele kombinacji.",
    ),
    Question(
        "Co solver (MIP) stara się osiągnąć w pierwszej kolejności?",
        (
            "Jak najwięcej napraw, ważonych pilnością",
            "Jak najniższy koszt statków",
            "Jak najkrótsze rejsy",
        ),
        0,
        "Najpierw liczba pilnych napraw. Dopiero przy takim samym wyniku wybiera tańszy plan: "
        "koszt statków plus wartość utraconej energii.",
    ),
    Question(
        "Status „najlepsze znalezione (limit czasu)” oznacza, że:",
        (
            "solver się zepsuł",
            "to na pewno najlepszy możliwy plan",
            "solver ma dobry plan, ale nie udowodnił, że lepszego nie ma",
        ),
        2,
        "Liczba możliwych planów jest ogromna. Po kilku sekundach solver oddaje najlepszy, jaki znalazł.",
    ),
    Question(
        "Po co używać heurystyki, skoro solver potrafi znaleźć lepszy plan?",
        (
            "Bo daje wynik w ułamku sekundy, także dla setek usterek",
            "Bo zawsze daje tańszy plan",
            "Bo nie wymaga danych o pogodzie",
        ),
        0,
        "Czas obliczeń solvera rośnie bardzo szybko z rozmiarem problemu. W symulacji wielodniowej "
        "plan liczony jest codziennie, więc liczy się szybkość.",
    ),
    Question(
        "Solver pokazuje „optimum dowiedzione”. Czy w prawdziwej farmie nie da się już lepiej?",
        (
            "Nie da się, to dowód matematyczny",
            "Da się: dowód dotyczy tylko uproszczonego modelu",
            "Da się zawsze, bo solver zgaduje",
        ),
        1,
        "Model pomija m.in. nadgodziny, awarie statków i zmiany cen energii, a operacje zaczyna "
        "tylko o wybranych godzinach.",
    ),
)
