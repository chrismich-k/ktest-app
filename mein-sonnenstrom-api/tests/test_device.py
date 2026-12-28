"""Devices send readings with keys of their own."""

from typing import Any

from conftest import client_with
from fastapi.testclient import TestClient
from test_access import KEYS, READINGS, Owned

from mein_sonnenstrom.api.device_keys import MAX_KEYS


def send(key: str, *readings: tuple[str, str, float]) -> Any:
    response = client_with(None).post(
        "/api/device/meter-readings",
        headers={"Authorization": f"Bearer {key}"},
        json={
            "readings": [
                {"meter": meter, "read_at": at, "energy_kwh": energy}
                for meter, at, energy in readings
            ]
        },
    )
    return response.json() if response.is_success else response.status_code


def test_each_device_has_its_own_key(owner: TestClient) -> None:
    owned = Owned(owner)
    keys = owned.path(KEYS)
    second = owner.post(keys, json={"name": "  ESP32 "}).json()
    at = "2026-03-01T12:00:00Z"
    assert send(owned.device_key, ("production", at, 200))["added"] == 1
    listed = owner.get(keys).json()
    assert [key["name"] for key in listed] == ["Logger", "ESP32"]
    assert listed[0]["last_used_at"] and not listed[1]["last_used_at"]
    assert "key_hash" not in listed[0]

    # without the first one the second still works
    assert owner.delete(f"{keys}/{owned.key_id}").status_code == 204
    assert send(owned.device_key, ("feed_in", at, 5)) == 401
    assert send(second["key"], ("feed_in", at, 5))["added"] == 1
    assert owner.delete(f"{keys}/{owned.key_id}").status_code == 404


def test_number_and_names_of_keys(owner: TestClient) -> None:
    owned = Owned(owner)
    keys = owned.path(KEYS)
    for name in ("", "  ", "x" * 101):
        assert owner.post(keys, json={"name": name}).status_code == 422
    for number in range(1, MAX_KEYS):
        created = owner.post(keys, json={"name": f"{number}"})
        assert created.status_code == 201
    assert owner.post(keys, json={"name": "too many"}).status_code == 409
    assert len(owner.get(keys).json()) == MAX_KEYS


def test_only_the_pv_meters_are_limited_by_its_power(
    owner: TestClient,
) -> None:
    owned = Owned(owner)  # 5 kWp
    noon, one = "2026-03-01T12:00:00Z", "2026-03-01T13:00:00Z"
    sent = send(
        owned.device_key,
        ("feed_in", noon, 100),
        ("feed_in", one, 120),
        ("grid_import", noon, 1000),
        ("grid_import", one, 1020),
        # from the grid, at a low price
        ("battery_charge", noon, 10),
        ("battery_charge", one, 21),
        # misread: a factor of ten
        ("grid_import", "2026-03-01T14:00:00Z", 10200),
        ("grid_import", "2026-03-01T15:00:00Z", 1021),
    )
    assert sent == {"added": 6, "unchanged": 0, "rejected": 2}
    states = {
        (r["meter"], r["energy_kwh"])
        for r in owner.get(owned.path(READINGS)).json()
    }
    assert ("grid_import", 1021) in states
    assert ("feed_in", 120) not in states


def test_last_readings(owner: TestClient) -> None:
    owned = Owned(owner)
    other = owner.post(owned.path(KEYS), json={"name": "Meter"}).json()["key"]

    def last(**params: str) -> Any:
        response = client_with(None).get(
            "/api/device/meter-readings/last",
            headers={"Authorization": f"Bearer {other}"},
            params=params,
        )
        if not response.is_success:
            return response.status_code
        return {
            r["meter"]: (r["read_at"], r["energy_kwh"])
            for r in response.json()
        }

    # also what somebody else has added
    midnight, noon = "2026-03-01T23:00:00Z", "2026-03-02T11:00:00Z"
    send(
        owned.device_key,
        ("production", midnight, 200),
        ("production", noon, 201.5),
        ("battery_charge", noon, 0),
    )
    assert last() == {
        "production": (noon, 201.5),
        "battery_charge": (noon, 0),
    }
    assert last(until="2026-03-02T00:00:00+01:00") == {
        "production": (midnight, 200)
    }
    assert last(until="1999-01-01T00:00:00Z") == {}
    # local time or UTC?
    assert last(until="2026-03-02T00:00:00") == 422
