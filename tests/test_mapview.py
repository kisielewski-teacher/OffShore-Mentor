"""Kadr mapy: port i wszystkie turbiny mają być widoczne także na telefonie."""

import math

import pytest
from hypothesis import given, strategies as st

from planner.mapview import fit_view


def _offset_px(lat, lon, view):
    """Odległość punktu od środka mapy w pikselach (Web Mercator, kafel 512 px jak w deck.gl)."""
    world = 512 * 2 ** view["zoom"]

    def y(value):
        return math.log(math.tan(math.pi / 4 + math.radians(value) / 2)) / (2 * math.pi) * world

    return abs(lon - view["longitude"]) / 360 * world, abs(y(lat) - y(view["latitude"]))


@given(st.lists(st.tuples(st.floats(54.0, 56.0), st.floats(14.0, 19.0)), min_size=1, max_size=40))
def test_every_point_fits_on_a_phone_sized_map(points):
    lats, lons = zip(*points)
    view = fit_view(lats, lons)
    for lat, lon in points:
        dx, dy = _offset_px(lat, lon, view)
        assert dx <= 330 / 2 and dy <= 500 / 2


def test_single_point_does_not_zoom_in_without_limit():
    assert fit_view([54.8], [16.9])["zoom"] == pytest.approx(10)
