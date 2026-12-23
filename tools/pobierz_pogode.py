"""Pobiera godzinowe dane pogodowe (Bałtyk, okolice farmy) i zapisuje CSV.

Uruchamiane ręcznie, raz: aplikacja korzysta potem z pliku w `data/` i działa
offline. Źródło: Open-Meteo (Marine + Historical Weather API), licencja CC BY 4.0,
dane pochodzą z reanalizy ERA5 (ECMWF) i modeli falowania.

    python tools/pobierz_pogode.py 2024
"""
import csv
import json
import sys
import urllib.request
from pathlib import Path

LAT, LON = 55.0, 16.9  # środek farmy (zgodnie z planner/plan.py)
OUT_DIR = Path(__file__).resolve().parent.parent / "data"


def _get(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=60) as r:
        return json.load(r)


def main(year: int) -> None:
    span = f"start_date={year}-01-01&end_date={year}-12-31"
    marine = _get(
        f"https://marine-api.open-meteo.com/v1/marine?latitude={LAT}&longitude={LON}"
        f"&{span}&hourly=wave_height"
    )["hourly"]
    wind = _get(
        f"https://archive-api.open-meteo.com/v1/archive?latitude={LAT}&longitude={LON}"
        f"&{span}&hourly=wind_speed_10m,wind_speed_100m&wind_speed_unit=ms"
    )["hourly"]
    if marine["time"] != wind["time"]:
        raise SystemExit("Różne osie czasu w odpowiedziach API")
    OUT_DIR.mkdir(exist_ok=True)
    path = OUT_DIR / f"pogoda_baltyk_{year}.csv"
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["time", "hs_m", "wind_ms", "wind100_ms"])
        for t, hs, ws, ws100 in zip(marine["time"], marine["wave_height"], wind["wind_speed_10m"], wind["wind_speed_100m"]):
            w.writerow([t] + ["" if v is None else v for v in (hs, ws, ws100)])
    print(f"Zapisano {len(marine['time'])} godzin do {path}")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 2024)
