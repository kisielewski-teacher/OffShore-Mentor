"""Scenariusze na realnych danych pogodowych (Bałtyk, 2024).

Dane godzinowe (wysokość fali Hs i wiatr 10 m) leżą w `data/` i są wczytywane
offline; skrypt `tools/pobierz_pogode.py` pobiera je z Open-Meteo (CC BY 4.0,
reanaliza ERA5 / ECMWF).
"""
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional

import pandas as pd

from planner.plan import Window

DATA_FILE = Path(__file__).resolve().parent.parent / "data" / "pogoda_baltyk_2024.csv"
_MONTHS_PL = [
    "styczeń", "luty", "marzec", "kwiecień", "maj", "czerwiec",
    "lipiec", "sierpień", "wrzesień", "październik", "listopad", "grudzień",
]


@lru_cache(maxsize=2)
def _load(path: str) -> pd.DataFrame:
    return pd.read_csv(path, parse_dates=["time"])


def load_weather(path: Optional[Path] = None) -> pd.DataFrame:
    """Wczytuje tabelę godzinową: time, hs_m, wind_ms (puste = brak pomiaru)."""
    return _load(str(path or DATA_FILE)).copy()


def available_scenarios(df: pd.DataFrame) -> Dict[str, int]:
    """Etykieta scenariusza -> godzina startu (indeks wiersza). Każdy miesiąc
    danych, o ile po jego początku zostaje co najmniej 30 dni danych."""
    out: Dict[str, int] = {}
    first = df["time"].dt.to_period("M")
    for period in sorted(first.unique()):
        idx = int(first.eq(period).idxmax())
        if idx + 30 * 24 <= len(df):
            out[f"{_MONTHS_PL[period.month - 1].capitalize()} {period.year}"] = idx
    return out


def wind_from_weather(df: pd.DataFrame, start_hour: int, horizon_days: int) -> List[float]:
    """Godzinowy wiatr 10 m od `start_hour`, liczony jak czas okien (NaN = brak)."""
    chunk = df.iloc[start_hour : start_hour + horizon_days * 24]
    return [float(v) for v in chunk["wind_ms"]]


def windows_from_weather(
    df: pd.DataFrame, start_hour: int, horizon_days: int, hs_thr: float, wind_thr: float
) -> List[Window]:
    """Zamienia dane godzinowe na okna pogodowe planera.

    Okno to maksymalny ciąg godzin, w których Hs i wiatr nie przekraczają
    progów (brak danych = godzina niebezpieczna). Wartości okna to maksima z
    jego godzin. Czas okien liczony jest od 0 = `start_hour`.
    """
    chunk = df.iloc[start_hour : start_hour + horizon_days * 24]
    ok = (chunk["hs_m"] <= hs_thr) & (chunk["wind_ms"] <= wind_thr)  # NaN -> False
    hs = chunk["hs_m"].to_numpy()
    wind = chunk["wind_ms"].to_numpy()
    windows: List[Window] = []
    run_start: Optional[int] = None
    flags = list(ok) + [False]  # wartownik zamykający ostatni ciąg
    for h, good in enumerate(flags):
        if good and run_start is None:
            run_start = h
        elif not good and run_start is not None:
            windows.append(
                Window(
                    win_id=f"W{len(windows) + 1:03d}",
                    start=run_start,
                    end=h,
                    hs_m=round(float(hs[run_start:h].max()), 2),
                    wind_ms=round(float(wind[run_start:h].max()), 1),
                )
            )
            run_start = None
    return windows
