"""Kadr mapy obejmujący wszystkie punkty (turbiny i port)."""

from __future__ import annotations

import math
from typing import Iterable

_TILE_PX = 512  # rozmiar świata przy zoom 0 w deck.gl
_MAX_ZOOM = 10.0


def _mercator(lat: float) -> float:
    """Pozycja pionowa jako ułamek obwodu świata."""
    return math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)) / (2 * math.pi)


def fit_view(lats: Iterable[float], lons: Iterable[float], width: int = 330, height: int = 500,
             margin: int = 45) -> dict:
    """Środek i przybliżenie, przy których punkty mieszczą się w oknie width×height (domyślnie telefon)."""
    lats, lons = list(lats), list(lons)
    top, bottom = _mercator(max(lats)), _mercator(min(lats))
    east, west = max(lons), min(lons)
    spans = (((east - west) / 360, width - 2 * margin), (top - bottom, height - 2 * margin))
    zoom = min([_MAX_ZOOM] + [math.log2(px / (span * _TILE_PX)) for span, px in spans if span > 0])
    middle = (top + bottom) / 2
    latitude = math.degrees(2 * math.atan(math.exp(middle * 2 * math.pi)) - math.pi / 2)
    return {"latitude": latitude, "longitude": (east + west) / 2, "zoom": zoom}
