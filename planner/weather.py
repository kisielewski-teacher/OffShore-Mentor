"""Scenariusze na realnych danych pogodowych (Bałtyk, 2023–2025).

Dane godzinowe (wysokość fali Hs, wiatr 10 m i 100 m) leżą w `data/` i są wczytywane
offline; skrypt `tools/pobierz_pogode.py` pobiera je z Open-Meteo (CC BY 4.0,
reanaliza ERA5 / ECMWF).
"""
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional

import pandas as pd

from planner.plan import WIND_SHEAR, Window

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
_MONTHS_PL = [
    "styczeń", "luty", "marzec", "kwiecień", "maj", "czerwiec",
    "lipiec", "sierpień", "wrzesień", "październik", "listopad", "grudzień",
]


@lru_cache(maxsize=2)
def _load(path: Optional[str]) -> pd.DataFrame:
    files = [path] if path else sorted(DATA_DIR.glob("pogoda_baltyk_*.csv"))
    return pd.concat([pd.read_csv(f, parse_dates=["time"]) for f in files], ignore_index=True)


def load_weather(path: Optional[Path] = None) -> pd.DataFrame:
    """Tabela godzinowa ze wszystkich lat: time, hs_m, wind_ms, wind100_ms (puste = brak pomiaru)."""
    return _load(str(path) if path else None).copy()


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
    """Godzinowy wiatr do liczenia produkcji, od `start_hour` (NaN = brak).

    Krzywa mocy przyjmuje wiatr 10 m, więc pomiar ze 100 m (bliższy piasty)
    jest przeliczany na równoważny wiatr 10 m tym samym prawem potęgowym.
    """
    chunk = df.iloc[start_hour : start_hour + horizon_days * 24]
    wind = chunk["wind_ms"]
    if "wind100_ms" in chunk:
        wind = (chunk["wind100_ms"] / (100 / 10) ** WIND_SHEAR).fillna(wind)
    return [float(v) for v in wind]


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
