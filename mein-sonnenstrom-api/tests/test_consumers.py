"""Single consumers with a counter that may start again at zero."""

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from conftest import client_with
from fastapi.testclient import TestClient
from test_access import CONSUMERS, KEYS, Owned

from mein_sonnenstrom.api.consumers import without_resets
from mein_sonnenstrom.api.device import MAX_CONSUMERS

NOON = datetime(2026, 3, 1, 12, tzinfo=UTC)


def send(key: str, name: str, *states: tuple[Any, float]) -> Any:
    response = client_with(None).post(
        "/api/device/consumer-readings",
        headers={"Authorization": f"Bearer {key}"},
        json={
            "name": name,
            "readings": [
                {"read_at": at, "energy_kwh": energy} for at, energy in states
            ],
        },
    )
    return response.json() if response.is_success else response.status_code


@pytest.mark.parametrize(
    ("states", "used"),
    [
        ([], []),
        ([100], [0]),
        ([100, 100.2, 100.5], [0, 0.2, 0.5]),
        # reset, already used a bit since
        ([100, 0.05, 0.25], [0, 0.05, 0.25]),
        ([100, 0, 0.2], [0, 0, 0.2]),
        # falls back a bit after a power cut
        ([100, 99.9, 100.1], [0, 0, 0.2]),
        # replaced by one that has counted more, or less but a lot
        ([100, 900, 900.1], [0, 0, 0.1]),
        ([100, 40, 40.1], [0, 0, 0.1]),
    ],
)
def test_resets(states: list[float], used: list[float]) -> None:
    times = [NOON + timedelta(minutes=15 * i) for i in range(len(states))]
    steady = without_resets(list(zip(times, states, strict=True)))
    assert [at for at, _ in steady] == times
    assert [energy for _, energy in steady] == pytest.approx(used)


def test_readings_of_a_plug(owner: TestClient) -> None:
    owned = Owned(owner)
    # as the script of a Shelly sends them: Unix time
    at = int(NOON.timestamp())
    states = [(at, 5), (at + 900, 5.1), (at + 1800, 0.02), (at + 2700, 0.1)]
    name = " Arbeitsplatz Chr "
    received = {"added": 4, "unchanged": 0, "rejected": 0}
    assert send(owned.device_key, name, *states) == received
    received = {"added": 0, "unchanged": 1, "rejected": 1}
    assert send(owned.device_key, name, states[0], (at + 900, 7)) == received

    listed = owner.get(owned.path(CONSUMERS)).json()
    assert [c["name"] for c in listed] == ["Arbeitsplatz Chr", "Desk"]
    del listed[0]["id"]
    assert listed[0] == {
        "name": "Arbeitsplatz Chr",
        "last_read_at": "2026-03-01T12:45:00Z",
        "last_energy_kwh": 0.1,
        "last_day_kwh": 0.2,
    }


def test_day_starts_at_local_midnight(owner: TestClient) -> None:
    owned = Owned(owner)
    send(
        owned.device_key,
        "Fridge",
        ("2026-03-01T22:50:00Z", 1),
        ("2026-03-01T23:10:00Z", 1.2),  # 00:10
        ("2026-03-01T23:25:00Z", 1.3),
    )
    listed = owner.get(owned.path(CONSUMERS)).json()
    assert listed[1]["last_day_kwh"] == pytest.approx(0.2)


def test_invalid_and_too_many(owner: TestClient) -> None:
    owned = Owned(owner)
    state = ("2026-03-01T12:00:00Z", 1)
    assert send("msk_wrong", "Fridge", state) == 401
    assert send(owned.device_key, "  ", state) == 422
    assert send(owned.device_key, "x" * 101, state) == 422
    assert send(owned.device_key, "Fridge") == 422
    assert send(owned.device_key, "Fridge", (state[0], -1)) == 422
    for number in range(1, MAX_CONSUMERS):
        assert send(owned.device_key, f"{number}", state)["added"] == 1
    assert send(owned.device_key, "one more", state) == 409
    # known ones still work, also with another key
    key = owner.post(owned.path(KEYS), json={"name": "Plug"}).json()["key"]
    assert send(key, "1", ("2026-03-01T12:15:00Z", 2))["added"] == 1


def test_delete(owner: TestClient) -> None:
    owned = Owned(owner)
    path = f"{owned.path(CONSUMERS)}/{owned.consumer_id}"
    assert owner.delete(path).status_code == 204
    assert owner.get(owned.path(CONSUMERS)).json() == []
    assert owner.delete(path).status_code == 404
