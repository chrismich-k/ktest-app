"""The export has all data of the user and nothing of anybody else."""

import io
import json
import zipfile
from typing import Any

from conftest import client_with, make_token
from fastapi.testclient import TestClient

EXPORT = "/api/me/export"
SYSTEMS = "/api/me/pv-systems"


def files_of(client: TestClient) -> dict[str, str]:
    response = client.get(EXPORT)
    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "application/zip"
    assert response.headers["cache-control"] == "no-store"
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        assert archive.testzip() is None
        return {n: archive.read(n).decode() for n in archive.namelist()}


def add_system(client: TestClient, name: str, *readings: Any) -> str:
    system = client.post(
        SYSTEMS,
        json={
            "name": name,
            "arrays": [{"name": "Süd", "peak_power_kwp": 5, "tilt_deg": 35}],
        },
    )
    assert system.status_code == 201, system.text
    system_id = system.json()["id"]
    if readings:
        added = client.post(
            f"{SYSTEMS}/{system_id}/meter-readings",
            json={
                "readings": [
                    {"meter": meter, "read_at": at, "energy_kwh": energy}
                    for meter, at, energy in readings
                ]
            },
        )
        assert added.status_code == 201, added.text
    return system_id


def test_without_data(owner: TestClient) -> None:
    files = files_of(owner)
    assert set(files) == {"LIESMICH.txt", "daten.json"}
    assert json.loads(files["daten.json"])["pv_systems"] == []


def test_has_all_own_data(owner: TestClient, stranger: TestClient) -> None:
    add_system(stranger, "Fremd", ("production", "2026-01-01T12:00:00Z", 7))
    # more on one day than the page shows
    times = [f"2026-07-01T{hour:02}:15:00Z" for hour in range(20)]
    first = add_system(
        owner,
        'Dach "Süd" / ../\\ Straße',
        *(("production", at, 768.123 + n) for n, at in enumerate(times)),
        ("feed_in", times[0], 100),
        ("grid_import", times[0], 50),
        ("battery_charge", times[0], 3),
    )
    add_system(owner, "§§§")
    created = owner.post(
        f"{SYSTEMS}/{first}/device-keys", json={"name": "Logger"}
    )
    key = created.json()["key"]

    sent = client_with(None).post(
        "/api/device/consumer-readings",
        headers={"Authorization": f"Bearer {key}"},
        json={
            "name": 'Arbeitsplatz "Chr"',
            "readings": [{"read_at": times[0], "energy_kwh": 1.5}],
        },
    )
    assert sent.status_code == 200, sent.text

    price = {"energy_price_ct": 31.5, "base_price_eur_per_year": 150}
    saved = owner.put(
        f"{SYSTEMS}/{first}/electricity-prices/2026-01-01", json=price
    )
    assert saved.status_code == 200, saved.text
    tariff = {"energy_price_ct": 39.14, "own_use_price_ct": 22.76}
    saved = owner.put(
        f"{SYSTEMS}/{first}/feed-in-tariffs/2026-01-01", json=tariff
    )
    assert saved.status_code == 200, saved.text

    files = files_of(owner)
    data = json.loads(files["daten.json"])
    assert data["account"] == owner.get("/api/me").json()
    systems = data["pv_systems"]
    readings = [system.pop("meter_readings") for system in systems]
    consumers = [system.pop("consumers") for system in systems]
    keys = [system.pop("device_keys") for system in systems]
    tariffs = [system.pop("feed_in_tariffs") for system in systems]
    assert tariffs == [[{"valid_from": "2026-01-01"} | tariff], []]
    prices = [system.pop("electricity_prices") for system in systems]
    assert prices == [[{"valid_from": "2026-01-01"} | price], []]
    assert systems == owner.get(SYSTEMS).json()
    assert [r["read_at"] for r in readings[0]["production"]] == times
    assert readings[0]["production"][1]["energy_kwh"] == 769.123
    assert readings[0]["feed_in"] == [{"read_at": times[0], "energy_kwh": 100}]
    assert readings[1] == {
        "production": [],
        "feed_in": [],
        "grid_import": [],
        "battery_charge": [],
        "battery_discharge": [],
    }
    assert [k["name"] for k in keys[0]] == ["Logger"]
    assert set(keys[0][0]) == {"id", "name", "created_at", "last_used_at"}
    assert keys[1] == []
    assert consumers == [
        [
            {
                "name": 'Arbeitsplatz "Chr"',
                "readings": [{"read_at": times[0], "energy_kwh": 1.5}],
            }
        ],
        [],
    ]

    folder = "zaehlerstaende/1-Dach-Süd-Straße"
    assert set(files) == {
        "LIESMICH.txt",
        "daten.json",
        f"{folder}-erzeugung.csv",
        f"{folder}-einspeisung.csv",
        f"{folder}-netzbezug.csv",
        f"{folder}-akku-ladung.csv",
        "verbraucher/1-Dach-Süd-Straße-1-Arbeitsplatz-Chr.csv",
    }
    lines = files[f"{folder}-erzeugung.csv"].splitlines()
    assert lines[0] == "read_at,energy_kwh"
    assert lines[1] == "2026-07-01T02:15:00+02:00,768.123"
    assert len(lines) == 21
    text = "".join(files.values())
    assert "Fremd" not in text
    assert key not in text and "key_hash" not in text


def test_hour_that_comes_twice(owner: TestClient) -> None:
    times = [f"2025-10-26T{at}:00Z" for at in ("00:30", "01:30", "02:30")]
    add_system(
        owner, "Dach", *(("feed_in", at, n) for n, at in enumerate(times))
    )
    files = files_of(owner)
    system = json.loads(files["daten.json"])["pv_systems"][0]
    stored = system["meter_readings"]["feed_in"]
    assert [r["read_at"] for r in stored] == times
    assert files["zaehlerstaende/1-Dach-einspeisung.csv"].splitlines()[1:] == [
        "2025-10-26T02:30:00+02:00,0.0",
        "2025-10-26T02:30:00+01:00,1.0",
        "2025-10-26T03:30:00+01:00,2.0",
    ]


def test_account_details() -> None:
    claims = {"name": 'Zoë "Z" Müller', "email": "zoe@example.invalid"}
    files = files_of(client_with(make_token("export-account", **claims)))
    account = json.loads(files["daten.json"])["account"]
    assert account["sub"] == "export-account"
    assert claims.items() <= account.items()
