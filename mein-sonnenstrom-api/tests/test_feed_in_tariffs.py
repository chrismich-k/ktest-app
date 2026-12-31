"""What is paid for energy fed in, and when."""

from fastapi.testclient import TestClient
from test_access import SYSTEM, TARIFFS, Owned
from test_day_curve import add_production, curve


def save(owned: Owned, day: str, price: float) -> int:
    return owned.owner.put(
        f"{owned.path(TARIFFS)}/{day}", json={"energy_price_ct": price}
    ).status_code


def test_save_change_delete(owner: TestClient) -> None:
    owned = Owned(owner)
    first = owned.path(TARIFFS) + "/2026-01-01"
    assert owner.delete(first).status_code == 204
    assert owner.delete(first).status_code == 404
    assert save(owned, "2026-03-01", 7.94) == 200
    assert save(owned, "2026-01-01", 9) == 200
    assert save(owned, "2026-01-01", 8.2) == 200
    assert save(owned, "2026-01-01", -1) == 422
    assert save(owned, "2026-02-30", 8) == 422
    assert owner.get(owned.path(TARIFFS)).json() == [
        {"valid_from": "2026-01-01", "energy_price_ct": 8.2},
        {"valid_from": "2026-03-01", "energy_price_ct": 7.94},
    ]


def test_in_the_curves(owner: TestClient) -> None:
    owned = Owned(owner)
    owner.delete(owned.path(TARIFFS) + "/2026-01-01")
    add_production(owned)
    save(owned, "2026-03-02", 8.2)
    save(owned, "2026-03-04", 0)
    assert {h["feed_in_tariff_ct"] for h in curve(owned)["hours"]} == {8.2}
    found = owner.get(owned.path(SYSTEM + "/month-curve")).json()["days"]
    assert [day["feed_in_tariff_ct"] for day in found] == [
        None,
        *[8.2] * 2,
        *[0] * 28,
    ]
