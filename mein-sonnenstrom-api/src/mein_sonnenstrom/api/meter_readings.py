"""Meter readings of a PV system: /api/me/pv-systems/{id}/meter-readings.

A reading is the state of an energy meter at a point in time, so the energy
between any two readings is their difference. Meters only count upwards:
readings that would break this are rejected, all or none of a request.
"""

import uuid
from datetime import UTC, datetime, timedelta
from itertools import pairwise
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException, status
from pydantic import AfterValidator, BaseModel, ConfigDict, Field
from sqlalchemy import delete, select

from mein_sonnenstrom.api.auth import CurrentUser
from mein_sonnenstrom.api.db import DbSession
from mein_sonnenstrom.api.models import Meter, MeterReading
from mein_sonnenstrom.api.pv_systems import get_system

router = APIRouter(prefix="/pv-systems/{system_id}/meter-readings")

MAX_READINGS = 10_000  # per PV system and meter
LOCAL_TIME = ZoneInfo("Europe/Berlin")


def _to_utc(value: datetime) -> datetime:
    """Times without an offset are German local time, as read off a clock."""
    if not 1990 <= value.year <= 2100:
        raise ValueError("must be between 1990 and now")
    if value.tzinfo is None:
        value = value.replace(tzinfo=LOCAL_TIME)
    value = value.astimezone(UTC).replace(microsecond=0)
    # some tolerance for a clock that is ahead
    if value > datetime.now(UTC) + timedelta(minutes=5):
        raise ValueError("must not be in the future")
    return value


class ReadingIn(BaseModel):
    meter: Meter
    read_at: Annotated[datetime, AfterValidator(_to_utc)]
    energy_kwh: Annotated[
        float,
        Field(ge=0, le=100_000_000, allow_inf_nan=False),
        # rounded like the column, to compare with stored values
        AfterValidator(lambda value: round(value, 3)),
    ]


class ReadingsIn(BaseModel):
    readings: Annotated[
        list[ReadingIn], Field(min_length=1, max_length=2 * MAX_READINGS)
    ]


class ReadingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    meter: Meter
    read_at: datetime
    energy_kwh: float


class Added(BaseModel):
    added: int
    # already stored with the same value, e.g. when a file is imported again
    unchanged: int


def _invalid(detail: str) -> HTTPException:
    return HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail)


def _merge(
    stored: dict[datetime, float], readings: list[ReadingIn]
) -> dict[datetime, float]:
    """The new readings of one meter, checked against the stored ones."""
    new: dict[datetime, float] = {}
    for reading in readings:
        at, energy = reading.read_at, reading.energy_kwh
        known = stored.get(at, new.get(at))
        if known is None:
            new[at] = energy
        elif known != energy:
            raise _invalid(f"two different readings at {at.isoformat()}")
    every = sorted((stored | new).items())
    if len(every) > MAX_READINGS:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"at most {MAX_READINGS} readings per meter",
        )
    for (_, before), (at, energy) in pairwise(every):
        if energy < before:
            raise _invalid(f"meter runs backwards at {at.isoformat()}")
    return new


@router.get("", response_model=list[ReadingOut])
def list_readings(
    system_id: uuid.UUID, user: CurrentUser, session: DbSession
) -> list[MeterReading]:
    get_system(session, user, system_id)
    return list(
        session.scalars(
            select(MeterReading)
            .where(MeterReading.pv_system_id == system_id)
            .order_by(MeterReading.read_at, MeterReading.meter)
        )
    )


@router.post("", status_code=status.HTTP_201_CREATED)
def add_readings(
    system_id: uuid.UUID,
    data: ReadingsIn,
    user: CurrentUser,
    session: DbSession,
) -> Added:
    # locked: the checks must see readings of a parallel request
    get_system(session, user, system_id, lock=True)
    added = 0
    for meter in Meter:
        readings = [r for r in data.readings if r.meter == meter]
        if not readings:
            continue
        stored = {
            row.read_at: row.energy_kwh
            for row in session.execute(
                select(MeterReading.read_at, MeterReading.energy_kwh).where(
                    MeterReading.pv_system_id == system_id,
                    MeterReading.meter == meter,
                )
            )
        }
        new = _merge(stored, readings)
        session.add_all(
            MeterReading(
                pv_system_id=system_id,
                meter=meter,
                read_at=at,
                energy_kwh=energy,
            )
            for at, energy in new.items()
        )
        added += len(new)
    session.commit()
    return Added(added=added, unchanged=len(data.readings) - added)


@router.delete("/{reading_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_reading(
    system_id: uuid.UUID,
    reading_id: uuid.UUID,
    user: CurrentUser,
    session: DbSession,
) -> None:
    get_system(session, user, system_id)
    deleted = session.scalar(
        delete(MeterReading)
        .where(
            MeterReading.id == reading_id,
            MeterReading.pv_system_id == system_id,
        )
        .returning(MeterReading.id)
    )
    if deleted is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "reading not found")
    session.commit()
