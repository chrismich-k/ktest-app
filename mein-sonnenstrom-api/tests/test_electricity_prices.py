"""Prices of electricity from the grid and what they are valid for."""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from test_access import PRICES, SYSTEM, Owned
from test_day_curve import add_production, curve


def save(owned: Owned, day: str, energy: Any, base: Any = 146) -> int:
    return owned.owner.put(
        f"{owned.path(PRICES)}/{day}",
        json={"energy_price_ct": energy, "base_price_eur_per_year": base},
    ).status_code


def listed(owned: Owned) -> list[tuple[str, float, float]]:
    return [
        tuple(price.values())
        for price in owned.owner.get(owned.path(PRICES)).json()
    ]


def test_save_change_delete(owner: TestClient) -> None:
    owned = Owned(owner)
    first = owned.path(PRICES) + "/2026-01-01"
    assert owner.delete(first).status_code == 204
    assert owner.delete(first).status_code == 404
    assert save(owned, "2027-01-01", 34.567, 150.6) == 200
    assert save(owned, "2026-01-01", 30) == 200
    assert save(owned, "2026-01-01", 32) == 200
    assert listed(owned) == [
        ("2026-01-01", 32, 146),
        ("2027-01-01", 34.567, 150.6),
    ]
    assert owner.delete(first).status_code == 204
    assert [price[0] for price in listed(owned)] == ["2027-01-01"]


def test_invalid(owner: TestClient) -> None:
    owned = Owned(owner)
    before = listed(owned)
    assert save(owned, "2026-02-30", 30) == 422
    assert save(owned, "2026-03-01", -1) == 422
    assert save(owned, "2026-03-01", 30, -1) == 422
    assert save(owned, "2026-03-01", 501) == 422
    assert save(owned, "2026-03-01", None) == 422
    assert listed(owned) == before


@pytest.mark.parametrize(
    ("start", "price", "base"),
    [
        # 2 March is the day with readings
        ("2026-03-02", 30, 0.4),
        ("2026-03-03", None, None),
    ],
)
def test_price_of_a_day(
    owner: TestClient, start: str, price: Any, base: Any
) -> None:
    owned = Owned(owner)
    owner.delete(owned.path(PRICES) + "/2026-01-01")
    add_production(owned)
    assert save(owned, start, 30) == 200
    found = curve(owned)
    assert {hour["energy_price_ct"] for hour in found["hours"]} == {price}
    assert found["base_price_eur"] == base


def test_price_changes_within_a_month(owner: TestClient) -> None:
    owned = Owned(owner)
    owner.delete(owned.path(PRICES) + "/2026-01-01")
    add_production(owned)
    save(owned, "2026-03-02", 30)
    save(owned, "2026-03-04", 40, 292)
    save(owned, "2026-04-01", 50)
    found = owner.get(owned.path(SYSTEM + "/month-curve")).json()["days"]
    assert [day["energy_price_ct"] for day in found] == [
        None,
        *[30] * 2,
        *[40] * 28,
    ]
    assert [day["base_price_eur"] for day in found[:4]] == [
        None,
        0.4,
        0.4,
        0.8,
    ]
