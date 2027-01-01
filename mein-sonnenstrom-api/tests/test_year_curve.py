"""Energy per day of a year, the same as in the months."""

from typing import Any

from fastapi.testclient import TestClient
from test_access import SYSTEM, Owned
from test_day_curve import add, add_production

# add() counts from the start of 2 March 2026


def curve(owned: Owned, year: int | None = None) -> dict[str, Any]:
    response = owned.owner.get(
        owned.path(SYSTEM + "/year-curve"),
        params={"year": year} if year else {},
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_no_day_with_many_readings(owner: TestClient) -> None:
    owned = Owned(owner)
    response = owner.get(owned.path(SYSTEM + "/year-curve"))
    assert (response.status_code, response.json()) == (200, None)


def test_only_for_the_owner(owner: TestClient, stranger: TestClient) -> None:
    owned = Owned(owner)
    add_production(owned)
    response = stranger.get(owned.path(SYSTEM + "/year-curve"))
    assert response.status_code == 404


def test_same_days_as_in_the_months(owner: TestClient) -> None:
    owned = Owned(owner)
    # 30 March to 2 April, from 1 o'clock on and until 13 o'clock: add()
    # counts in winter time
    quarters = range(3 * 96 + 49)
    add(owned, "production", {q: 200 + q * 0.1 for q in quarters}, 28)
    add(owned, "feed_in", {q: 100 + q * 0.04 for q in quarters}, 28)
    add(owned, "grid_import", {q: 1000 + q * 0.05 for q in quarters}, 28)
    found = curve(owned)
    assert (found["year"], found["years"]) == (2026, [2026])
    assert found["months"] == ["2026-03", "2026-04"]
    assert len(found["days"]) == 365
    assert found["days"][0]["day"] == "2026-01-01"
    assert found["days"][-1]["day"] == "2026-12-31"
    for month in found["months"]:
        response = owner.get(
            owned.path(SYSTEM + "/month-curve"), params={"month": month}
        )
        days = [d for d in found["days"] if d["day"].startswith(month)]
        assert days == response.json()["days"]
        assert any(d["metered_kwh"] is not None for d in days)
    assert found["until"] == "2026-04-02T11:00:00Z"


def test_years(owner: TestClient) -> None:
    owned = Owned(owner)
    add_production(owned)
    # 1 March 2024
    add(owned, "production", {q: q * 0.1 for q in range(97)}, days=-731)
    newest = curve(owned)
    assert (newest["year"], newest["years"]) == (2026, [2024, 2026])
    assert newest["months"] == ["2026-03"]
    older = curve(owned, 2024)
    assert (older["year"], older["months"]) == (2024, ["2024-03"])
    assert len(older["days"]) == 366
    # without readings
    assert curve(owned, 2025)["year"] == 2026


def test_wrong_years(owner: TestClient) -> None:
    owned = Owned(owner)
    for wrong in ("1999", "2100", "26-03", "x"):
        response = owner.get(
            owned.path(SYSTEM + "/year-curve"), params={"year": wrong}
        )
        assert response.status_code == 422, wrong
