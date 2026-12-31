"""Nobody reads or changes somebody else's PV system.

The endpoints come from the app itself, so a new one is tested without being
added here. If it needs a body, add one to BODIES.
"""

import uuid
from typing import Any

import pytest
from conftest import KEY, client_with, make_token
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from mein_sonnenstrom.api.main import app

SYSTEMS = "/api/me/pv-systems"
SYSTEM = SYSTEMS + "/{system_id}"
READINGS = SYSTEM + "/meter-readings"
KEYS = SYSTEM + "/device-keys"
CONSUMERS = SYSTEM + "/consumers"
PRICES = SYSTEM + "/electricity-prices"
TARIFFS = SYSTEM + "/feed-in-tariffs"

NEW_SYSTEM = {
    "name": "Roof",
    "arrays": [{"name": "South", "peak_power_kwp": 5}],
}
BODIES: dict[tuple[str, str], Any] = {
    ("PUT", SYSTEM): NEW_SYSTEM | {"name": "Changed"},
    ("POST", KEYS): {"name": "Logger"},
    ("PUT", TARIFFS + "/{valid_from}"): {"energy_price_ct": 7},
    ("PUT", PRICES + "/{valid_from}"): {
        "energy_price_ct": 35,
        "base_price_eur_per_year": 120,
    },
    ("POST", READINGS): {
        "readings": [
            {
                "meter": "production",
                "read_at": "2026-02-01T12:00:00Z",
                "energy_kwh": 200,
            }
        ]
    },
}

# Everything outside /api/me is open to the internet: add an endpoint here
# only if it shows nothing about a user or has a check of its own.
WITHOUT_LOGIN = {
    ("GET", "/api/health"),
    ("GET", "/api/postal-codes/{postal_code}/municipalities"),
    # only redirects to Keycloak
    ("GET", "/api/login-deletion"),
    # needs a device key
    ("POST", "/api/device/meter-readings"),
    ("GET", "/api/device/meter-readings/last"),
    ("POST", "/api/device/consumer-readings"),
}

ENDPOINTS = [
    (method.upper(), path)
    for path, methods in app.openapi()["paths"].items()
    for method in methods
]
OF_USER = [e for e in ENDPOINTS if e not in WITHOUT_LOGIN]
OF_SYSTEM = [e for e in ENDPOINTS if "{system_id}" in e[1]]


class Owned:
    """A PV system with a reading and a device key."""

    def __init__(self, owner: TestClient) -> None:
        self.owner = owner
        system = owner.post(SYSTEMS, json=NEW_SYSTEM)
        assert system.status_code == 201, system.text
        self.id = system.json()["id"]
        self.array_id = system.json()["arrays"][0]["id"]
        added = owner.post(
            self.path(READINGS),
            json={
                "readings": [
                    {
                        "meter": "production",
                        "read_at": "2026-01-01T12:00:00Z",
                        "energy_kwh": 100,
                    }
                ]
            },
        )
        assert added.status_code == 201, added.text
        self.reading_id = owner.get(self.path(READINGS)).json()[0]["id"]
        key = owner.post(self.path(KEYS), json=BODIES["POST", KEYS])
        assert key.status_code == 201, key.text
        self.device_key = key.json()["key"]
        self.key_id = key.json()["id"]
        sent = client_with(None).post(
            "/api/device/consumer-readings",
            headers={"Authorization": f"Bearer {self.device_key}"},
            json={
                "name": "Desk",
                "readings": [
                    {"read_at": "2026-01-01T12:00:00Z", "energy_kwh": 1}
                ],
            },
        )
        assert sent.status_code == 200, sent.text
        price = owner.put(
            self.path(PRICES) + "/2026-01-01",
            json={"energy_price_ct": 30, "base_price_eur_per_year": 100},
        )
        assert price.status_code == 200, price.text
        tariff = owner.put(
            self.path(TARIFFS) + "/2026-01-01", json={"energy_price_ct": 8}
        )
        assert tariff.status_code == 200, tariff.text
        self.valid_from = "2026-01-01"
        self.consumer_id = owner.get(self.path(CONSUMERS)).json()[0]["id"]

    def path(self, template: str) -> str:
        path = template.replace("{system_id}", self.id)
        for part in ("reading_id", "key_id", "consumer_id", "valid_from"):
            path = path.replace(f"{{{part}}}", getattr(self, part, ""))
        return path

    def request(
        self, client: TestClient, method: str, template: str
    ) -> tuple[int, str]:
        response = client.request(
            method, self.path(template), json=BODIES.get((method, template))
        )
        return response.status_code, response.text

    def state(self) -> list[Any]:
        responses = [
            self.owner.get(path)
            for path in (
                SYSTEMS,
                self.path(READINGS),
                self.path(KEYS),
                self.path(CONSUMERS),
                self.path(PRICES),
                self.path(TARIFFS),
            )
        ]
        assert all(r.status_code == 200 for r in responses)
        return [r.json() for r in responses]


@pytest.fixture
def owned(owner: TestClient) -> Owned:
    return Owned(owner)


def test_endpoints_are_found() -> None:
    assert len(OF_SYSTEM) >= 11
    assert set(ENDPOINTS) >= WITHOUT_LOGIN


@pytest.mark.parametrize(("method", "path"), OF_USER)
def test_is_behind_the_login_proxy(method: str, path: str) -> None:
    """It and the check of the origin only cover /api/me."""
    assert path == "/api/me" or path.startswith("/api/me/")


@pytest.mark.parametrize(("method", "path"), OF_USER)
def test_needs_login(
    method: str, path: str, owned: Owned, anonymous: TestClient
) -> None:
    before = owned.state()
    path = path.replace("{number}", "SEE900000000000")
    status, _ = owned.request(anonymous, method, path)
    assert status == 401
    assert owned.state() == before


@pytest.mark.parametrize(("method", "path"), OF_SYSTEM)
def test_stranger_finds_nothing(
    method: str, path: str, owned: Owned, stranger: TestClient
) -> None:
    before = owned.state()
    status, text = owned.request(stranger, method, path)
    # the same answer as for a PV system that does not exist
    assert (status, text) == (404, '{"detail":"PV system not found"}')
    assert owned.state() == before


@pytest.mark.parametrize(("method", "path"), OF_SYSTEM)
def test_owner_has_access(method: str, path: str, owned: Owned) -> None:
    """Otherwise the 404 above would prove nothing."""
    status, text = owned.request(owned.owner, method, path)
    assert 200 <= status < 300, text


def test_list_shows_only_own_systems(
    owned: Owned, stranger: TestClient
) -> None:
    assert stranger.get(SYSTEMS).json() == []
    other = Owned(stranger)
    assert [s["id"] for s in stranger.get(SYSTEMS).json()] == [other.id]
    assert [s["id"] for s in owned.owner.get(SYSTEMS).json()] == [owned.id]


def test_parts_of_other_systems_are_unknown(
    owned: Owned, stranger: TestClient
) -> None:
    """The own PV system in the path, but the ID of somebody else's part."""
    before = owned.state()
    other = Owned(stranger)
    reading = f"{other.path(READINGS)}/{owned.reading_id}"
    assert stranger.delete(reading).status_code == 404
    key = f"{other.path(KEYS)}/{owned.key_id}"
    assert stranger.delete(key).status_code == 404
    consumer = f"{other.path(CONSUMERS)}/{owned.consumer_id}"
    assert stranger.delete(consumer).status_code == 404
    array = {"id": owned.array_id, "name": "Mine", "peak_power_kwp": 1}
    changed = stranger.put(
        other.path(SYSTEM), json={"name": "Roof", "arrays": [array]}
    )
    assert changed.status_code == 422
    assert owned.state() == before


def test_device_key_is_only_for_readings_of_its_system(
    owned: Owned, stranger: TestClient, anonymous: TestClient
) -> None:
    other = Owned(stranger)
    before = other.state()
    headers = {"Authorization": f"Bearer {owned.device_key}"}
    sent = anonymous.post(
        "/api/device/meter-readings",
        headers=headers,
        json=BODIES["POST", READINGS],
    )
    assert (sent.status_code, sent.json()["added"]) == (200, 1)
    assert len(owned.owner.get(owned.path(READINGS)).json()) == 2
    assert other.state() == before
    last = anonymous.get(
        "/api/device/meter-readings/last", headers=headers
    ).json()
    assert [r["energy_kwh"] for r in last] == [
        max(
            r["energy_kwh"]
            for r in owned.owner.get(owned.path(READINGS)).json()
        )
    ]
    # it is no login
    assert anonymous.get(SYSTEMS, headers=headers).status_code == 401
    # and without a valid one nothing is stored
    for wrong in ("", "Bearer msk_wrong"):
        sent = anonymous.post(
            "/api/device/meter-readings",
            headers={"Authorization": wrong},
            json=BODIES["POST", READINGS],
        )
        assert sent.status_code == 401
        last = anonymous.get(
            "/api/device/meter-readings/last",
            headers={"Authorization": wrong},
        )
        assert last.status_code == 401


@pytest.mark.parametrize(
    "change",
    [
        {"exp": 1},
        {"aud": "another-app"},
        {"iss": "https://keycloak.example.invalid/realms/another"},
        {"key": rsa.generate_private_key(65537, 2048)},
    ],
    ids=["expired", "other audience", "other issuer", "other key"],
)
def test_invalid_tokens_are_rejected(change: dict[str, Any]) -> None:
    sub = str(uuid.uuid4())
    assert client_with(make_token(sub, KEY)).get(SYSTEMS).status_code == 200
    client = client_with(make_token(sub, **change))
    assert client.get(SYSTEMS).status_code == 401


def test_writing_needs_own_origin(owned: Owned) -> None:
    before = owned.state()
    for method, path in OF_USER:
        if method == "GET":
            continue
        response = owned.owner.request(
            method,
            owned.path(path),
            json=BODIES.get((method, path)),
            headers={"Origin": "https://other.example.invalid"},
        )
        assert response.status_code == 403, (method, path)
    assert owned.state() == before
