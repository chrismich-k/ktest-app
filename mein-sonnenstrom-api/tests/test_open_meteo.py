"""Which cells of the satellite data are asked for, and their mean."""

import math
from datetime import UTC, date, datetime
from typing import Any

import pytest

from mein_sonnenstrom.api import open_meteo
from mein_sonnenstrom.api.open_meteo import Source, cost, satellite_cells

DAY = date(2026, 6, 1)
NOON, ONE = (datetime(2026, 6, 1, hour, tzinfo=UTC) for hour in (12, 13))


@pytest.mark.parametrize(
    "place", [(50.98, 6.98), (47.5, 10.0), (54.95, 8.35), (38.72, -9.14)]
)
def test_satellite_cells(place: tuple[float, float]) -> None:
    cells = satellite_cells(*place)
    assert len({cell[:2] for cell in cells}) == 4
    assert all(0 <= weight <= 1 for _, _, weight in cells)
    assert sum(weight for _, _, weight in cells) == pytest.approx(1)
    # the true centres are half a cell from the corners asked for
    north = sum((a + 0.025 - place[0]) * w for a, _, w in cells) * 111.2
    east = sum((b + 0.025 - place[1]) * w for _, b, w in cells) * 111.2
    assert north == pytest.approx(4)
    assert east * math.cos(math.radians(place[0])) == pytest.approx(-3)


def fake(
    monkeypatch: pytest.MonkeyPatch, gap: bool = False
) -> list[tuple[Any, ...]]:
    """Radiation that rises evenly to the north; at one o'clock with a gap in
    the last cell."""
    asked: list[tuple[Any, ...]] = []

    def hourly(host: str, path: str, *args: Any) -> dict[Any, Any]:
        asked.append((host, *args))
        if host == "archive-api":
            return {NOON: [20.0, 3.0], ONE: [21.0, 3.0]}
        value = args[0] * 10
        missing = gap and len(asked) == 4
        return {
            NOON: [value, value + 1, value + 2],
            ONE: [value, None if missing else value, value],
        }

    monkeypatch.setattr(open_meteo, "_hourly", hourly)
    return asked


def test_mean_of_the_cells(monkeypatch: pytest.MonkeyPatch) -> None:
    asked = fake(monkeypatch)
    hours = open_meteo.fetch(Source.SATELLITE, 50.98, 6.98, DAY, DAY)
    assert [hour.ends_at for hour in hours] == [NOON, ONE]
    # the corner that belongs to the point 4 km north
    expected = (50.98 + 4 / 111.2 - 0.025) * 10
    assert hours[0].global_horizontal == pytest.approx(expected)
    assert hours[0].direct_normal == pytest.approx(expected + 1)
    assert hours[0].diffuse_horizontal == pytest.approx(expected + 2)
    assert (hours[0].temperature, hours[0].wind_speed) == (20.0, 3.0)
    *satellite, air = asked
    assert [args[0] for args in satellite] == ["satellite-api"] * 4
    assert all(args[-1] == "nearest" for args in satellite)
    # the air comes from the place itself
    assert air[:3] == ("archive-api", 50.98, 6.98)
    assert cost(Source.SATELLITE, DAY, DAY) == len(asked)


def test_no_mean_without_all_cells(monkeypatch: pytest.MonkeyPatch) -> None:
    fake(monkeypatch, gap=True)
    hours = open_meteo.fetch(Source.SATELLITE, 50.98, 6.98, DAY, DAY)
    assert [hour.ends_at for hour in hours] == [NOON]


def test_forecasts_come_from_the_place(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    asked: list[tuple[Any, ...]] = []

    def hourly(host: str, path: str, *args: Any) -> dict[Any, Any]:
        asked.append(args)
        return {}

    monkeypatch.setattr(open_meteo, "_hourly", hourly)
    for source in (Source.FORECAST, Source.DAY_AHEAD):
        open_meteo.fetch(source, 50.98, 6.98, DAY, DAY)
        assert cost(source, DAY, DAY) == 1
    assert [args[:2] for args in asked] == [(50.98, 6.98)] * 2
