"""Energy per day of a month, from the readings of all meters."""

from typing import Any

from fastapi.testclient import TestClient
from test_access import SYSTEM, Owned
from test_day_curve import add, add_production

# add() counts from the start of 2 March 2026


def curve(owned: Owned, month: str | None = None) -> dict[str, Any]:
    response = owned.owner.get(
        owned.path(SYSTEM + "/month-curve"),
        params={"month": month} if month else {},
    )
    assert response.status_code == 200, response.text
    return response.json()


def column(found: dict[str, Any], key: str) -> dict[int, float]:
    """Values by the day of the month, without missing ones."""
    return {
        int(day["day"][8:]): day[key]
        for day in found["days"]
        if day[key] is not None
    }


def test_no_day_with_many_readings(owner: TestClient) -> None:
    owned = Owned(owner)
    response = owner.get(owned.path(SYSTEM + "/month-curve"))
    assert (response.status_code, response.json()) == (200, None)


def test_days_of_all_meters(owner: TestClient) -> None:
    owned = Owned(owner)
    # 2 to 4 March, up to midnight: 9.6 kWh a day
    add(owned, "production", {q: 200 + q * 0.1 for q in range(3 * 96 + 1)})
    # from 3 March 12 o'clock on
    add(
        owned,
        "grid_import",
        {q: 1000 + q * 0.05 for q in range(96 + 48, 3 * 96 + 1)},
    )
    found = curve(owned)
    assert (found["month"], found["months"]) == ("2026-03", ["2026-03"])
    assert [day["day"] for day in found["days"]][::30] == [
        "2026-03-01",
        "2026-03-31",
    ]
    assert column(found, "metered_kwh") == {2: 9.6, 3: 9.6, 4: 9.6}
    assert column(found, "grid_import_kwh") == {4: 4.8}
    assert column(found, "feed_in_kwh") == {}
    assert column(found, "computed_kwh") == {}
    assert (found["until"], found["has_battery"]) == (None, False)


def test_summer_time(owner: TestClient) -> None:
    owned = Owned(owner)
    # 27 to 30 March; the 29th has 23 hours
    start = 25 * 96
    add(
        owned,
        "production",
        {start + q: 200 + q * 0.1 for q in range(4 * 96 - 4 + 1)},
    )
    assert column(curve(owned), "metered_kwh") == {
        27: 9.6,
        28: 9.6,
        29: 9.2,
        30: 9.6,
    }


def test_day_that_is_not_over(owner: TestClient) -> None:
    owned = Owned(owner)
    # 3 March: production until 12:45, grid import until 15 o'clock
    add(owned, "production", {q: 200 + q * 0.1 for q in range(96 + 52)})
    add(owned, "grid_import", {q: 1000 + q * 0.05 for q in range(96 + 61)})
    found = curve(owned)
    assert column(found, "metered_kwh") == {2: 9.6, 3: 4.8}
    assert column(found, "grid_import_kwh") == {2: 4.8, 3: 2.4}
    assert found["until"] == "2026-03-03T11:00:00Z"


def test_missing_readings_around_midnight(owner: TestClient) -> None:
    owned = Owned(owner)
    # 2 hours are missing before 3 March, 4 hours before 4 March
    gaps = {*range(96 - 7, 97), *range(2 * 96 - 15, 2 * 96 + 1)}
    add(
        owned,
        "production",
        {q: 200 + q * 0.1 for q in range(4 * 96 + 1) if q not in gaps},
    )
    assert column(curve(owned), "metered_kwh") == {2: 9.6, 5: 9.6}


def test_battery_added_later(owner: TestClient) -> None:
    owned = Owned(owner)
    add(owned, "production", {q: 200 + q * 0.1 for q in range(3 * 96 + 1)})
    # from 4 March on
    states = {2 * 96 + q: q * 0.02 for q in range(97)}
    add(owned, "battery_charge", states)
    add(owned, "battery_discharge", states)
    found = curve(owned)
    assert found["has_battery"] is True
    assert column(found, "battery_charge_kwh") == {1: 0, 2: 0, 3: 0, 4: 1.92}


def test_month_without_readings(owner: TestClient) -> None:
    owned = Owned(owner)
    add_production(owned)
    add(owned, "production", {q: 300 + q for q in range(1, 97)}, days=61)
    found = curve(owned, "2026-03")
    assert (found["month"], found["months"]) == (
        "2026-03",
        ["2026-03", "2026-05"],
    )
    # the newest day is in another month
    assert found["until"] is None
    assert curve(owned, "2026-04")["month"] == "2026-05"
    for wrong in ("2026-13", "2026", "2026-03-01"):
        response = owner.get(
            owned.path(SYSTEM + "/month-curve"), params={"month": wrong}
        )
        assert response.status_code == 422, wrong
