"""Everything stored about the logged-in user, as a ZIP: /api/me/export.

- daten.json: account, PV systems and all meter readings
- zaehlerstaende/...csv: the readings of one meter each, which the import on
  the page reads (meter-readings.ts); ISO 8601 times with offset, decimal
  points
- LIESMICH.txt: what is in it, for the user

The file is made in memory (the container has no writable disk), so readings
are read and compressed piece by piece.
"""

import io
import json
import re
import zipfile
from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from mein_sonnenstrom.api.auth import CurrentUser, User
from mein_sonnenstrom.api.db import DbSession
from mein_sonnenstrom.api.device_keys import DeviceKeyOut, keys_of
from mein_sonnenstrom.api.meter_readings import LOCAL_TIME
from mein_sonnenstrom.api.models import (
    Meter,
    MeterReading,
    PvSystem,
)
from mein_sonnenstrom.api.pv_systems import SystemOut, list_systems

router = APIRouter(prefix="/export")

ROWS_AT_ONCE = 5_000
METER_NAMES = {
    Meter.PRODUCTION: "erzeugung",
    Meter.FEED_IN: "einspeisung",
    Meter.GRID_IMPORT: "netzbezug",
    Meter.BATTERY_CHARGE: "akku-ladung",
    Meter.BATTERY_DISCHARGE: "akku-entladung",
}

README = """\
Deine Daten aus meinSonnenstrom, Stand {now:%d.%m.%Y, %H:%M} Uhr

daten.json
  Alles, was zu deinem Konto gespeichert ist: Name und E-Mail-Adresse,
  deine Anlagen mit den Angaben aus dem Marktstammdatenregister und alle
  Zählerstände. Uhrzeiten in UTC, Energie in kWh, Leistung in kW und kWp.
  Von den Schlüsseln deiner Geräte stehen nur Name und Zeitpunkt der
  Erstellung und letzten Benutzung da.

zaehlerstaende/*.csv
  Die Zählerstände je Anlage und Zähler in kWh. Uhrzeiten in deutscher
  Zeit mit Zeitzone (ISO 8601), Zahlen mit Dezimalpunkt, Spalten durch
  Komma getrennt. Du kannst die Dateien in meinSonnenstrom wieder
  importieren.
  In einem deutschen Excel nicht doppelklicken, sondern über "Daten" >
  "Aus Text/CSV" öffnen und als Gebietsschema Englisch wählen.

Nicht enthalten sind berechnete Werte und Wetterdaten.
"""


def _readings(
    session: Session, system: PvSystem, meter: Meter
) -> Iterator[tuple[datetime, float]]:
    rows = session.execute(
        select(MeterReading.read_at, MeterReading.energy_kwh)
        .where(
            MeterReading.pv_system_id == system.id,
            MeterReading.meter == meter,
        )
        .order_by(MeterReading.read_at),
        execution_options={"yield_per": ROWS_AT_ONCE},
    )
    for at, energy in rows:
        yield at.astimezone(UTC), energy


def _json(
    session: Session, user: User, systems: list[PvSystem], now: datetime
) -> Iterator[str]:
    """The readings one by one: all at once could need too much memory."""

    def text(value: Any) -> str:
        return json.dumps(value, ensure_ascii=False, indent=1)

    account = text(user.model_dump(mode="json"))
    yield f'{{"exported_at": "{now.isoformat()}",\n"account": {account},\n'
    yield '"pv_systems": ['
    for number, system in enumerate(systems):
        data = SystemOut.model_validate(system).model_dump(mode="json")
        data["device_keys"] = [
            DeviceKeyOut.model_validate(key).model_dump(mode="json")
            for key in keys_of(session, system.id)
        ]
        yield (",\n" if number else "\n") + text(data).removesuffix("\n}")
        yield ',\n "meter_readings": {'
        for place, meter in enumerate(Meter):
            yield ("," if place else "") + f'\n  "{meter}": ['
            separator = "\n"
            for at, energy in _readings(session, system, meter):
                yield (
                    f'{separator}   {{"read_at": "{at:%Y-%m-%dT%H:%M:%SZ}",'
                    f' "energy_kwh": {energy}}}'
                )
                separator = ",\n"
            yield "]"
        yield "}}"
    yield "]}\n"


def _csv(session: Session, system: PvSystem, meter: Meter) -> Iterator[str]:
    yield "read_at,energy_kwh\r\n"
    for utc, energy in _readings(session, system, meter):
        yield f"{utc.astimezone(LOCAL_TIME).isoformat()},{energy}\r\n"


def _file_name(number: int, system: PvSystem, meter: Meter) -> str:
    """Numbered, since names can be equal or have no usable letters."""
    name = re.sub(r"[^\w]+", "-", system.name).strip("-_")[:40]
    parts = [str(number), name, METER_NAMES[meter]]
    return f"zaehlerstaende/{'-'.join(filter(None, parts))}.csv"


@router.get(
    "",
    response_class=Response,
    responses={200: {"content": {"application/zip": {}}}},
)
def export(user: CurrentUser, session: DbSession) -> Response:
    # one state of the database for all files
    session.connection(
        execution_options={"isolation_level": "REPEATABLE READ"}
    )
    now = datetime.now(LOCAL_TIME).replace(microsecond=0)
    systems = list_systems(user, session)
    file = io.BytesIO()
    with zipfile.ZipFile(file, "w", zipfile.ZIP_DEFLATED) as archive:

        def add(name: str, parts: Iterator[str]) -> None:
            info = zipfile.ZipInfo(name, now.timetuple()[:6])
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            with archive.open(info, "w") as entry:
                for part in parts:
                    entry.write(part.encode())

        add("LIESMICH.txt", iter([README.format(now=now)]))
        add("daten.json", _json(session, user, systems, now))
        for number, system in enumerate(systems, start=1):
            for meter in Meter:
                # no files for meters without readings
                if next(_readings(session, system, meter), None):
                    add(
                        _file_name(number, system, meter),
                        _csv(session, system, meter),
                    )
    return Response(
        file.getvalue(),
        media_type="application/zip",
        headers={
            "Content-Disposition": "attachment; "
            f'filename="mein-sonnenstrom-{now:%Y-%m-%d}.zip"',
            "Cache-Control": "no-store",
        },
    )
