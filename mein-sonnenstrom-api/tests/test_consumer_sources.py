"""Where the energy of consumers came from, by the mix of each hour."""

from datetime import timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from test_access import SYSTEM, Owned
from test_consumers import send
from test_day_curve import MIDNIGHT, NOON, add, add_production, curve

from mein_sonnenstrom.api.consumer_sources import household_mix, sources_of

HOURS = [MIDNIGHT + timedelta(hours=i) for i in range(5)]


def add_all(owned: Owned, last: int = 96) -> tuple[str, str]:
    """Two consumers with 0.2 kWh an hour: one all day, one until noon."""
    add_production(owned)
    # of 2 kWh at noon 1.2 kWh are fed in; always 0.4 kWh from the grid
    add(
        owned,
        "feed_in",
        {q: 50 + min(max(q - NOON, 0), 4) * 0.3 for q in range(97)},
    )
    add(owned, "grid_import", {q: 1000 + q * 0.1 for q in range(last + 1)})
    for name, end in (("All day", 97), ("Morning", NOON + 1)):
        send(
            owned.device_key,
            name,
            *(
                ((MIDNIGHT + timedelta(minutes=15 * q)).isoformat(), q * 0.05)
                for q in range(end)
            ),
        )
    ids = {c["name"]: c["id"] for c in curve(owned)["consumers"]}
    return ids["All day"], ids["Morning"]


def test_hours_and_their_sums(owner: TestClient) -> None:
    owned = Owned(owner)
    all_day, morning = add_all(owned)
    found = [hour["consumers_sources"] for hour in curve(owned)["hours"]]
    grid_only = {"roof_kwh": 0, "battery_kwh": 0, "grid_kwh": 0.2}
    assert found[3][all_day] == found[3][morning] == grid_only
    # 0.8 kWh from the roof and 0.4 kWh from the grid
    assert found[12][all_day] == pytest.approx(
        {"roof_kwh": 0.1333, "battery_kwh": 0, "grid_kwh": 0.0667}
    )
    assert found[12][morning] is None

    for path, at in (("/month-curve", 1), ("/year-curve", 31 + 28 + 1)):
        days: list[dict[str, Any]] = owner.get(
            owned.path(SYSTEM + path)
        ).json()["days"]
        sources = days[at]["consumers_sources"]
        # not the mix of the whole day, by which 8 % came from the roof
        assert sources[all_day] == pytest.approx(
            {"roof_kwh": 0.1333, "battery_kwh": 0, "grid_kwh": 4.6667}
        )
        assert sources[morning] == pytest.approx(
            {"roof_kwh": 0, "battery_kwh": 0, "grid_kwh": 2.4}
        )
        assert set(days[at + 1]["consumers_sources"].values()) == {None}


def test_only_hours_of_all_meters(owner: TestClient) -> None:
    owned = Owned(owner)
    # the grid import is known until 6 o'clock
    all_day, _ = add_all(owned, last=24)
    found = [hour["consumers_sources"] for hour in curve(owned)["hours"]]
    assert [i for i, h in enumerate(found) if h[all_day]] == [*range(6)]
    days = owner.get(owned.path(SYSTEM + "/month-curve")).json()["days"]
    assert days[1]["consumers_sources"][all_day]["grid_kwh"] == 1.2


def mix(**values: list[float | None]) -> list[Any]:
    """The battery has readings from the end of the first hour on."""
    return household_mix(
        lambda meter: values.get(meter.value, [0.0] * 4), HOURS, HOURS[1]
    )


def test_mix_with_a_battery() -> None:
    found = mix(
        production=[3, 3, 0, 0],
        feed_in=[2, 1, 0, 0.5],
        grid_import=[1, 0, 0.5, 0],
        # before there was a battery its value does not matter
        battery_charge=[None, 1, 0, 0],
        battery_discharge=[None, 0, 1.5, 1],
    )
    assert found == [
        (0.5, 0, 0.5),
        (1, 0, 0),
        (0, 0.75, 0.25),
        # half of what came out of the battery was fed in
        (0, 1, 0),
    ]


def test_mix_without_an_answer() -> None:
    assert mix(
        # nothing used, missing, more fed in than produced: a bit and a lot
        production=[0, None, 1, 1],
        feed_in=[0, 0, 1.1, 2],
        grid_import=[0, 1, 1, 1],
    ) == [None, None, (0, 0, 1), None]


def test_sum_leaves_out_what_is_unknown() -> None:
    shares = (0.5, 0.25, 0.25)
    assert sources_of([1, None, 2], [shares, shares, None]) == sources_of(
        [1], [shares]
    )
    assert sources_of([1, None], [None, shares]) is None
