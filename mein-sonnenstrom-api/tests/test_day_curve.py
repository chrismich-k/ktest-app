"""Energy per hour of a day, from the readings of all meters."""

from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi.testclient import TestClient
from test_access import READINGS, SYSTEM, Owned
from test_consumers import send

DAY = "2026-03-02"
# local midnight, in winter time
MIDNIGHT = datetime(2026, 3, 1, 23, tzinfo=UTC)
NOON = 12 * 4


def add(
    owned: Owned, meter: str, states: dict[int, float], days: int = 0
) -> None:
    """States by the number of quarter hours since midnight, `days` later."""
    response = owned.owner.post(
        owned.path(READINGS),
        json={
            "readings": [
                {
                    "meter": meter,
                    "read_at": (
                        MIDNIGHT + timedelta(days=days, minutes=15 * quarter)
                    ).isoformat(),
                    "energy_kwh": energy,
                }
                for quarter, energy in states.items()
            ]
        },
    )
    assert response.status_code == 201, response.text


def curve(owned: Owned, day: str | None = DAY) -> dict[str, Any]:
    response = owned.owner.get(
        owned.path(SYSTEM + "/day-curve"), params={"day": day} if day else {}
    )
    assert response.status_code == 200, response.text
    return response.json()


def hours(owned: Owned) -> list[dict[str, Any]]:
    return curve(owned)["hours"]


def add_production(owned: Owned) -> None:
    # 2 kWh from 12 to 13 o'clock, nothing before and after
    add(
        owned,
        "production",
        {q: 200 + min(max(q - NOON, 0), 4) * 0.5 for q in range(97)},
    )


def test_hours_of_all_meters(owner: TestClient) -> None:
    owned = Owned(owner)
    add_production(owned)
    add(
        owned,
        "feed_in",
        {q: 50 + min(max(q - NOON, 0), 4) * 0.3 for q in range(97)},
    )
    add(owned, "grid_import", {q: 1000 + q * 0.1 for q in range(97)})
    day = hours(owned)
    assert len(day) == 24
    assert (day[12]["metered_kwh"], day[12]["feed_in_kwh"]) == (2, 1.2)
    assert (day[11]["metered_kwh"], day[11]["feed_in_kwh"]) == (0, 0)
    assert {hour["grid_import_kwh"] for hour in day} == {0.4}


def test_missing_readings_of_a_meter(owner: TestClient) -> None:
    owned = Owned(owner)
    add_production(owned)
    # the device was off from 6 to 8 o'clock
    add(
        owned,
        "grid_import",
        {q: 1000 + q * 0.1 for q in range(97) if not 24 < q < 32},
    )
    day = hours(owned)
    assert {hour["feed_in_kwh"] for hour in day} == {None}
    missing = [i for i, h in enumerate(day) if h["grid_import_kwh"] is None]
    assert missing == [6, 7]
    assert None not in {hour["metered_kwh"] for hour in day}


def test_battery(owner: TestClient) -> None:
    owned = Owned(owner)
    add_production(owned)
    assert curve(owned)["has_battery"] is False
    # 1 kWh into it from 12 to 13 o'clock, 0.8 kWh out of it from 18 to 20
    add(
        owned,
        "battery_charge",
        {q: 10 + min(max(q - NOON, 0), 4) * 0.25 for q in range(97)},
    )
    add(
        owned,
        "battery_discharge",
        {q: 8 + min(max(q - 18 * 4, 0), 8) * 0.1 for q in range(97)},
    )
    found = curve(owned)
    assert found["has_battery"] is True
    charged = [hour["battery_charge_kwh"] for hour in found["hours"]]
    discharged = [hour["battery_discharge_kwh"] for hour in found["hours"]]
    assert charged == [1 if i == 12 else 0 for i in range(24)]
    assert discharged == [0.4 if i in (18, 19) else 0 for i in range(24)]


def test_day_before_the_battery(owner: TestClient) -> None:
    owned = Owned(owner)
    add_production(owned)
    # the first reading at the end of the day
    add(owned, "battery_charge", {96: 0})
    assert curve(owned)["has_battery"] is False


def test_nearest_day_with_readings(owner: TestClient) -> None:
    owned = Owned(owner)
    # 2, 6 and 7 March; the last state of a day is before midnight
    for days in (0, 4, 5):
        add(
            owned,
            "production",
            {q: 200 + 100 * days + q for q in range(1, 96)},
            days=days,
        )
    for wanted, shown in {
        None: "2026-03-07",
        "2026-03-06": "2026-03-06",
        "2026-03-03": "2026-03-02",
        "2026-03-04": "2026-03-02",
        "2026-03-05": "2026-03-06",
        "2020-01-01": "2026-03-02",
        "2030-01-01": "2026-03-07",
    }.items():
        assert curve(owned, wanted)["day"] == shown, wanted
    middle = curve(owned, "2026-03-06")
    assert (middle["previous_day"], middle["next_day"]) == (
        "2026-03-02",
        "2026-03-07",
    )
    assert (middle["first_day"], middle["last_day"]) == (
        "2026-03-02",
        "2026-03-07",
    )


def test_consumers(owner: TestClient) -> None:
    owned = Owned(owner)
    add_production(owned)

    def at(quarter: float) -> str:
        return (MIDNIGHT + timedelta(minutes=15 * quarter)).isoformat()

    # 0.4 kWh an hour from 10:30 on, reset at 12, no Wi-Fi from 14 to 16
    # o'clock, off from 17 on
    states = [
        (at(q), 5 + (q - 42) * 0.1 if q < 48 else (q - 48) * 0.1)
        for q in (*range(42, 57), *range(64, 69))
    ]
    # a reset loses the energy just before it
    send(owned.device_key, "Fridge", *states)
    found = curve(owned)
    assert [c["name"] for c in found["consumers"]] == ["Desk", "Fridge"]
    desk, fridge = (c["id"] for c in found["consumers"])
    used = [hour["consumers_kwh"] for hour in found["hours"]]
    assert {hour[desk] for hour in used} == {None}
    assert {i: h[fridge] for i, h in enumerate(used) if h[fridge]} == {
        10: 0.2,
        11: 0.3,
        12: 0.4,
        13: 0.4,
        16: 0.4,
    }
    # as sums the same, but the energy without Wi-Fi is known then
    response = owner.get(owned.path(SYSTEM + "/month-curve"))
    days = [day["consumers_kwh"][fridge] for day in response.json()["days"]]
    assert days == [None, 2.5, *[None] * 29]
