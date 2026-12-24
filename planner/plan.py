from dataclasses import dataclass
from typing import List, Tuple, Dict, Optional, Sequence, Set
import math
import random

# ------------------------------
#   DATA CLASSES
# ------------------------------


@dataclass
class Fault:
    fault_id: str
    turbine_id: str
    reported_h: int
    repair_hours: int
    priority: int
    lat: float
    lon: float
    power_mw: float = 12.0  # moc znamionowa turbiny [MW]


@dataclass
class Window:
    win_id: str
    start: int
    end: int
    hs_m: float
    wind_ms: float


@dataclass
class Vessel:
    vessel_id: str
    name: str
    teams: int
    speed_kn: float
    day_cost_pln: float


# ------------------------------
#   HELPERS
# ------------------------------


def feasible(w: Window, hs_thr: float, wind_thr: float) -> bool:
    """Czy okno pogodowe spełnia progi?"""
    return (w.hs_m <= hs_thr) and (w.wind_ms <= wind_thr)


def haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Odległość w km między dwoma punktami geograficznymi."""
    R = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    lat1_r = math.radians(lat1)
    lat2_r = math.radians(lat2)
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1_r) * math.cos(lat2_r) * math.sin(dlon / 2) ** 2
    )
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c


def transit_time_km(distance_km: float, speed_knots: float) -> float:
    """Czas tranzytu w godzinach dla odległości [km] i prędkości [węzły]."""
    speed_kmh = speed_knots * 1.852
    if speed_kmh <= 0:
        return float("inf")
    return distance_km / speed_kmh


# Jeden zespół pracuje najwyżej tyle godzin w każdych kolejnych 24 godzinach.
TEAM_HOURS_PER_DAY = 12
# Przerwa krótsza niż tyle godzin nie jest odpoczynkiem: praca rozdzielona takimi
# przerwami musi się zmieścić w zmianie o długości 24 - REST_HOURS.
REST_HOURS = 11
# Zespół w każdym tygodniu (168 h liczonych od godziny 0 planu) pracuje najwyżej
# WEEK_WORK_HOURS. Przy jednym zespole statek ma też WEEK_REST_HOURS wolnego bez
# przerwy; przy dwóch liczy się tylko suma godzin (bez przydziału do zespołów).
WEEK_HOURS = 168
WEEK_WORK_HOURS = 48
WEEK_REST_HOURS = 35


def daily_hour_limit(vessel: Vessel) -> int:
    """Ile godzin w każdych 24 może pracować statek (2 zespoły = całą dobę)."""
    return min(24, TEAM_HOURS_PER_DAY * vessel.teams)


def _shift_fits(busy: Sequence[int], start: int, end: int) -> bool:
    """Czy zmiana zawierająca [start, end) zostawia `REST_HOURS` na odpoczynek."""

    def work(a: int, b: int) -> List[int]:
        return [h for h in range(max(a, 0), min(b, len(busy))) if busy[h]]

    first, last = start, end
    while last - first <= 24 - REST_HOURS:
        before, after = work(first - REST_HOURS, first), work(last, last + REST_HOURS)
        if not before and not after:
            return True
        first = min(before, default=first)
        last = max(after, default=last - 1) + 1
    return False


def _keeps_rest(busy: Sequence[int], start: int, end: int, limit: int) -> bool:
    """Czy dołożenie pracy w [start, end) nie łamie odpoczynku ani limitu w żadnych 24 h."""
    if not _shift_fits(busy, start, end):
        return False
    hours = [
        1 if start <= h < end or (0 <= h < len(busy) and busy[h]) else 0
        for h in range(start - 23, end + 23)
    ]
    total = sum(hours[:24])
    for i in range(24, len(hours)):
        if total > limit:
            return False
        total += hours[i] - hours[i - 24]
    return total <= limit


def weekly_hour_limit(vessel: Vessel) -> int:
    return WEEK_WORK_HOURS * vessel.teams


def _keeps_week(busy: Sequence[int], start: int, end: int, work: int, rest: int) -> bool:
    """Czy po dołożeniu pracy w [start, end) każdy dotknięty tydzień ma najwyżej
    `work` godzin pracy i `rest` godzin wolnego bez przerwy.
    """
    for week in range(start // WEEK_HOURS, (end - 1) // WEEK_HOURS + 1):
        total = run = longest = 0
        for h in range(week * WEEK_HOURS, (week + 1) * WEEK_HOURS):
            if start <= h < end or (h < len(busy) and busy[h]):
                total += 1
                run = 0
            else:
                run += 1
                longest = max(longest, run)
        if total > work or longest < rest:
            return False
    return True


def earliest_free_start(
    busy: Sequence[int], earliest: int, duration: int, latest_end: int, limit: int = 24,
    week_limit: int = WEEK_HOURS,
) -> Optional[int]:
    """Pierwsza godzina >= `earliest`, od której statek jest wolny przez
    `duration` godzin i kończy najpóźniej w `latest_end`; None, gdy takiej nie ma.
    Przy `limit` < 24 (jeden zespół) pilnuje też `limit` godzin pracy w każdych
    24 h, `REST_HOURS` nieprzerwanego odpoczynku oraz reguł tygodniowych.
    Godziny poza tablicą `busy` są wolne.
    """
    if duration > limit and limit < 24:
        return None
    start = earliest
    while start + duration <= latest_end:
        for h in range(start + duration - 1, start - 1, -1):
            if h < len(busy) and busy[h]:
                start = h + 1
                break
        else:
            end = start + duration
            weekly_rest = WEEK_REST_HOURS if limit < 24 else 0
            if (limit >= 24 or _keeps_rest(busy, start, end, limit)) and _keeps_week(
                busy, start, end, week_limit, weekly_rest
            ):
                return start
            start += 1
    return None


def bill_days(rows: List[Dict], vessels: Sequence[Vessel], paid: Set[Tuple[str, int]]) -> float:
    """Wpisuje do wierszy `cost_pln`: jedna stawka dobowa za każdy dzień pracy
    statku, niezależnie od liczby operacji. Koszt dnia dostaje pierwsza
    operacja, która go zaczyna; `paid` (statek, dzień) jest uzupełniane.
    Zwraca sumę dopisanych kosztów.
    """
    rate = {v.vessel_id: v.day_cost_pln for v in vessels}
    total = 0.0
    for row in sorted((r for r in rows if r["start"] is not None), key=lambda r: r["start"]):
        days = {(row["vessel_id"], d) for d in range(row["start"] // 24, (row["end"] - 1) // 24 + 1)}
        row["cost_pln"] = len(days - paid) * rate[row["vessel_id"]]
        paid |= days
        total += row["cost_pln"]
    return total


# ------------------------------
#   PLANNING HEURISTIC
# ------------------------------


def plan_repairs(
    faults: List[Fault],
    windows: List[Window],
    vessels: List[Vessel],
    hs_thr: float = 1.5,
    wind_thr: float = 15.0,
    port_lat: float = 54.580,
    port_lon: float = 16.860,
    *,
    usage: Optional[Dict[str, List[int]]] = None,
) -> Tuple[List[Dict], float]:
    """
    Planuje naprawy w oknach pogodowych z uwzględnieniem tranzytu (tam i z powrotem) oraz kosztów.
    Zwraca listę zadań (harmonogram) oraz łączny koszt.

    `usage` to opcjonalny słownik zajętości statków (godzina -> 0/1), mutowany
    in-place. Pozwala wywołującemu (np. symulacji wielodniowej) przenosić
    zajętość statków między kolejnymi wywołaniami. Gdy nie podany, zachowanie
    jest identyczne jak dotychczas (świeża, pusta tablica zajętości).
    """
    # Sortuj usterki: priorytet, czas zgłoszenia
    faults_sorted = sorted(faults, key=lambda f: (f.priority, f.reported_h))

    horizon = max([w.end for w in windows]) if windows else 7 * 24
    if usage is None:
        usage = {v.vessel_id: [0] * (horizon + 1) for v in vessels}  # 0=free, 1=busy
    else:
        for v in vessels:
            arr = usage.setdefault(v.vessel_id, [])
            if len(arr) < horizon + 1:
                arr.extend([0] * (horizon + 1 - len(arr)))

    schedule: List[Dict] = []
    # dni opłacone wcześniej (przeniesiona zajętość statków)
    paid = {(vid, h // 24) for vid, hours in usage.items() for h, busy in enumerate(hours) if busy}

    for f in faults_sorted:
        assigned = False
        # Odległość port -> turbina
        distance_km = haversine(port_lat, port_lon, f.lat, f.lon)

        # W pierwszym oknie, w którym któryś statek zdąży (tranzyt + naprawa + powrót),
        # wybierz ten, który skończy najwcześniej (przy remisie pierwszy z listy).
        # Start to pierwsza wolna godzina statku, więc w jednym oknie może on
        # wykonać kilka operacji po kolei.
        for w in sorted(windows, key=lambda w: w.start):
            if not feasible(w, hs_thr, wind_thr):
                continue

            best = None  # (end, start, statek, transit_h)
            for v in vessels:
                transit_h = transit_time_km(distance_km, v.speed_kn)
                operation_h = 2 * math.ceil(transit_h) + int(f.repair_hours)
                start = earliest_free_start(
                    usage[v.vessel_id], max(w.start, f.reported_h), operation_h, w.end,
                    daily_hour_limit(v), weekly_hour_limit(v),
                )
                if start is None:
                    continue
                if best is None or start + operation_h < best[0]:
                    best = (start + operation_h, start, v, transit_h)
            if best is None:
                continue

            end, start, v, transit_h = best
            if end > len(usage[v.vessel_id]):
                usage[v.vessel_id].extend([0] * (end - len(usage[v.vessel_id])))
            # Zajmij sloty
            for h in range(start, end):
                usage[v.vessel_id][h] = 1

            schedule.append(
                {
                    "fault_id": f.fault_id,
                    "turbine_id": f.turbine_id,
                    "start": start,
                    "end": end,
                    "vessel_id": v.vessel_id,
                    "vessel_name": v.name,
                    "cost_pln": 0.0,  # uzupełnia bill_days
                    "priority": f.priority,
                    "distance_km": round(distance_km, 2),
                    "transit_h": round(transit_h, 2),
                    "win_id": w.win_id,
                }
            )
            assigned = True
            break

        if not assigned:
            schedule.append(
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

    return schedule, bill_days(schedule, vessels, paid)


# ------------------------------
#   STRACONA ENERGIA
# ------------------------------

# Średni współczynnik wykorzystania mocy farmy offshore na Bałtyku. Używany, gdy
# nie znamy wiatru w danej godzinie (brak serii lub brak pomiaru).
CAPACITY_FACTOR = 0.45

# Uproszczona krzywa mocy turbiny [m/s na wysokości piasty]. Wartości jak w turbinach
# referencyjnych: DTU 10 MW (4 / 11,4 / 25, piasta 119 m) i IEA 15 MW (3 / 10,59 / 25,
# piasta 150 m; raport NREL/TP-5000-75698).
CUT_IN_MS = 3.0
RATED_MS = 11.5
CUT_OUT_MS = 25.0
# Wiatr w danych jest z 10 m; na piaście (ok. 140 m) wieje mocniej (prawo potęgowe,
# wykładnik 0,11 dla otwartego morza: Hsu i in. 1994, J. Appl. Meteorol. 33).
WIND_SHEAR = 0.11
HUB_WIND_FACTOR = (140 / 10) ** WIND_SHEAR

# Zaokrąglenie z pierwszej polskiej aukcji offshore (URE, 17.12.2025: 476,88-492,32
# zł/MWh). To cena wsparcia, nie rynkowa; użytkownik może ją zmienić w aplikacji.
DEFAULT_ENERGY_PRICE_PLN_MWH = 500.0


def capacity_factor(wind_10m_ms: Optional[float]) -> float:
    """Ułamek mocy znamionowej (0..1) przy danym wietrze na 10 m."""
    v = wind_10m_ms
    if v is None or v != v or v < 0:  # brak pomiaru, NaN albo błędna wartość
        return CAPACITY_FACTOR
    hub = v * HUB_WIND_FACTOR
    if hub < CUT_IN_MS or hub > CUT_OUT_MS:
        return 0.0
    if hub >= RATED_MS:
        return 1.0
    return (hub**3 - CUT_IN_MS**3) / (RATED_MS**3 - CUT_IN_MS**3)


def energy_mwh(
    power_mw: float, start_h: int, end_h: int, wind: Optional[Sequence[float]] = None
) -> float:
    """Energia, którą turbina wyprodukowałaby w godzinach [start_h, end_h)."""
    hours = max(0, int(end_h) - int(start_h))
    if wind is None:
        return power_mw * CAPACITY_FACTOR * hours
    return power_mw * sum(
        capacity_factor(wind[h] if 0 <= h < len(wind) else None)
        for h in range(int(start_h), int(start_h) + hours)
    )


def lost_energy_mwh(
    fault: Fault, row: Optional[Dict], horizon_h: int, wind: Optional[Sequence[float]] = None
) -> float:
    """Energia [MWh] niewyprodukowana przez turbinę z usterką.

    Przestój trwa od zgłoszenia do końca naprawy (bez powrotu statku do portu).
    Dla usterki niezaplanowanej (`row` pusty lub `start is None`) liczymy do
    końca horyzontu, więc to dolne oszacowanie straty. `wind` to godzinowy wiatr
    na 10 m od godziny 0 planu; bez niego liczy się średni współczynnik.
    """
    start = None if row is None else row.get("start")
    if start is None or start != start:  # None albo NaN (po przejściu przez DataFrame)
        repaired_at = horizon_h
    else:
        return_h = (row["end"] - row["start"] - fault.repair_hours) // 2
        repaired_at = row["end"] - return_h
    return energy_mwh(fault.power_mw, fault.reported_h, repaired_at, wind)


def total_lost_energy_mwh(
    faults: List[Fault],
    schedule: List[Dict],
    horizon_h: int,
    wind: Optional[Sequence[float]] = None,
) -> float:
    """Suma strat energii [MWh] dla wszystkich usterek względem harmonogramu."""
    rows = {r["fault_id"]: r for r in schedule}
    return sum(lost_energy_mwh(f, rows.get(f.fault_id), horizon_h, wind) for f in faults)


# ------------------------------
#   TEST DATA GENERATORS
# ------------------------------

# Baltic Sea wind farm ~40 km north of Ustka port (54.580, 16.860)
# Minimum lat 54.80 keeps all turbines well offshore (coast ~54.58 N)
_FARM_CENTER_LAT = 55.00
_FARM_CENTER_LON = 16.90
_FARM_RADIUS_DEG = 0.20
_FARM_MIN_LAT = 54.80

# Moce turbin morskich spotykane na farmach [MW].
TURBINE_POWERS_MW = (8.0, 10.0, 12.0, 15.0)


def gen_faults(
    n: int = 30, seed: int = 42, arrival_horizon_h: Optional[int] = None
) -> List[Fault]:
    """Generuje n losowych usterek turbin w farmie wiatrowej.

    `arrival_horizon_h`, gdy podany, rozciąga czas zgłoszenia usterek
    (`reported_h`) na cały ten horyzont (godziny) - używane przez symulację
    wielodniową, aby usterki napływały w czasie, a nie tylko w pierwszych 48h.
    Górna granica jest pomniejszona o 1, bo dzienne okno przyjęcia w symulacji
    to [dzień*24, dzień*24+24) - wartość równa dokładnie horyzontowi wypadłaby
    poza ostatnim dniem. Domyślnie (`None`) zachowanie jest identyczne jak
    dotychczas (0-48h).
    """
    rng = random.Random(seed)
    # osobny generator: losowanie mocy nie zmienia pozostałych danych usterek
    power_rng = random.Random(f"moc-{seed}")
    max_report_h = (arrival_horizon_h - 1) if arrival_horizon_h is not None else 48
    max_report_h = max(max_report_h, 0)
    faults = []
    for i in range(n):
        lat = _FARM_CENTER_LAT + rng.uniform(-_FARM_RADIUS_DEG, _FARM_RADIUS_DEG)
        lat = max(lat, _FARM_MIN_LAT)  # zawsze na morzu
        lon = _FARM_CENTER_LON + rng.uniform(-_FARM_RADIUS_DEG, _FARM_RADIUS_DEG)
        faults.append(
            Fault(
                fault_id=f"F{i+1:03d}",
                turbine_id=f"T{i+1:03d}",
                reported_h=rng.randint(0, max_report_h),
                repair_hours=rng.choice([4, 6, 8, 12, 16]),
                priority=rng.randint(1, 3),
                lat=round(lat, 5),
                lon=round(lon, 5),
                power_mw=power_rng.choice(TURBINE_POWERS_MW),
            )
        )
    return faults


def gen_windows(
    horizon_days: int = 14, seed: int = 42, hs_thr: float = 1.5, wind_thr: float = 15.0
) -> List[Window]:
    """Okna pogodowe losowej pogody przy podanych progach.

    Okresy spokojne (Hs ≤ 1,4 m, wiatr ≤ 14 m/s) są oknami już przy progach
    domyślnych. Okresy gorsze mają falę albo wiatr ponad domyślne progi i stają
    się oknami dopiero po ich podniesieniu. Sąsiednie okresy w progach to jedno okno.
    """
    calm = _calm_periods(horizon_days, seed)
    horizon_h = horizon_days * 24
    wind = synthetic_wind(calm, horizon_h, seed=seed)  # ten sam, z którego liczona jest energia
    sea = random.Random(f"fala-{seed}")

    periods, previous_end, swell = [], 0, 0
    for w in calm + [Window("", horizon_h, horizon_h, 0.0, 0.0)]:
        if w.start > previous_end:
            gap_wind = wind[previous_end]
            if gap_wind > 15.0:
                hs = sea.uniform(0.8, 2.6)
            else:
                # przy słabym wietrze decyduje fala; co drugi taki okres jest tylko trochę
                # za wysoki, żeby podniesienie progu o 0,5 m zawsze coś dawało
                low, high = (1.6, 2.0) if swell % 2 == 0 else (2.0, 2.6)
                hs, swell = sea.uniform(low, high), swell + 1
            periods.append(Window("", previous_end, w.start, round(hs, 2), gap_wind))
        if w.start < horizon_h:
            periods.append(w)
        previous_end = w.end

    merged: List[Window] = []
    for w in periods:
        if not feasible(w, hs_thr, wind_thr):
            continue
        if merged and merged[-1].end == w.start:
            last = merged[-1]
            merged[-1] = Window("", last.start, w.end, max(last.hs_m, w.hs_m), max(last.wind_ms, w.wind_ms))
        else:
            merged.append(w)
    return [Window(f"W{i:03d}", w.start, w.end, w.hs_m, w.wind_ms) for i, w in enumerate(merged, 1)]


def _calm_periods(horizon_days: int, seed: int) -> List[Window]:
    """Spokojne okresy: na przemian ze złą pogodą, w granicach progów domyślnych."""
    rng = random.Random(seed)
    windows = []
    h = 0
    horizon_h = horizon_days * 24
    win_id = 1
    while h < horizon_h:
        # okno niesprzyjające (zła pogoda)
        bad_len = rng.randint(6, 36)
        h += bad_len
        if h >= horizon_h:
            break
        # okno sprzyjające (dobra pogoda)
        good_len = rng.randint(8, 48)
        end = min(h + good_len, horizon_h)
        windows.append(
            Window(
                win_id=f"W{win_id:03d}",
                start=h,
                end=end,
                hs_m=round(rng.uniform(0.3, 1.4), 2),
                wind_ms=round(rng.uniform(3.0, 14.0), 1),
            )
        )
        win_id += 1
        h = end
    return windows


def synthetic_wind(windows: List[Window], horizon_h: int, seed: int = 42) -> List[float]:
    """Godzinowy wiatr 10 m [m/s] pasujący do syntetycznych okien pogodowych.

    W oknie wieje tyle, ile podaje okno; poza oknami (zła pogoda) losowo
    8-22 m/s, osobno dla każdego ciągu godzin.
    """
    rng = random.Random(f"wiatr-{seed}")
    wind: List[Optional[float]] = [None] * horizon_h
    for w in windows:
        for h in range(max(w.start, 0), min(w.end, horizon_h)):
            wind[h] = w.wind_ms
    bad = None
    for h, v in enumerate(wind):
        if v is None:
            bad = bad if bad is not None else round(rng.uniform(8.0, 22.0), 1)
            wind[h] = bad
        else:
            bad = None
    return wind


def gen_vessels(seed: int = 42, count: int = 3) -> List[Vessel]:
    """Zwraca flotę statków serwisowych.

    Domyślnie (`count=3`) zwraca dokładnie dotychczasową stałą flotę (V01-V03).
    `count` > 3 dogenerowuje dodatkowe statki (na bazie wzorców) - przydatne do
    scenariuszy "co jeśli dodamy kolejny statek" w symulacji wielodniowej.
    `count` < 3 zwraca odpowiedni prefiks floty.
    """
    _ = seed  # zachowany dla spójności API
    templates = [
        Vessel(vessel_id="V01", name="Baltic Hawk", teams=2, speed_kn=12.0, day_cost_pln=45_000),
        Vessel(vessel_id="V02", name="North Star", teams=1, speed_kn=10.0, day_cost_pln=32_000),
        Vessel(vessel_id="V03", name="Sea Falcon", teams=2, speed_kn=14.0, day_cost_pln=58_000),
    ]
    if count <= len(templates):
        return templates[:count]

    vessels = list(templates)
    for i in range(len(templates), count):
        base = templates[i % len(templates)]
        vessels.append(
            Vessel(
                vessel_id=f"V{i+1:02d}",
                name=f"{base.name} II",
                teams=base.teams,
                speed_kn=base.speed_kn,
                day_cost_pln=base.day_cost_pln,
            )
        )
    return vessels
