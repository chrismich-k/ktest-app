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
from sqlalchemy import Date, Select, delete, func, or_, select
from sqlalchemy.orm import Session

from mein_sonnenstrom.api.auth import CurrentUser
from mein_sonnenstrom.api.db import DbSession
from mein_sonnenstrom.api.models import Meter, MeterReading
from mein_sonnenstrom.api.pv_systems import get_system

router = APIRouter(prefix="/pv-systems/{system_id}/meter-readings")

# per PV system and meter: 14 years of a reading every 15 minutes
MAX_READINGS = 500_000
MAX_PER_REQUEST = 20_000
# Days with more readings than this are shown and used with their first one
# only, at midnight for a device that sends all the time.
MAX_PER_DAY = 4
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


class StateIn(BaseModel):
    """What a meter shows at a point in time."""

    read_at: Annotated[datetime, AfterValidator(_to_utc)]
    energy_kwh: Annotated[
        float,
        Field(ge=0, le=100_000_000, allow_inf_nan=False),
        # rounded like the column, to compare with stored values
        AfterValidator(lambda value: round(value, 3)),
    ]


class ReadingIn(StateIn):
    meter: Meter


class ReadingsIn(BaseModel):
    readings: Annotated[
        list[ReadingIn], Field(min_length=1, max_length=MAX_PER_REQUEST)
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


type States = dict[datetime, float]


def states_around(
    session: Session,
    system_id: uuid.UUID,
    meter: Meter,
    readings: list[ReadingIn],
) -> States:
    """Stored readings in the time of the new ones and the next on either
    side: all that matters to check the new ones."""
    columns = select(MeterReading.read_at, MeterReading.energy_kwh).where(
        MeterReading.pv_system_id == system_id, MeterReading.meter == meter
    )
    at = MeterReading.read_at
    first = min(r.read_at for r in readings)
    last = max(r.read_at for r in readings)
    queries = (
        columns.where(at < first).order_by(at.desc()).limit(1),
        columns.where(at.between(first, last)),
        columns.where(at > last).order_by(at).limit(1),
    )
    return {
        row.read_at: row.energy_kwh
        for query in queries
        for row in session.execute(query)
    }


def add_states(
    session: Session, system_id: uuid.UUID, meter: Meter, states: States
) -> None:
    if not states:
        return
    count = session.scalar(
        select(func.count())
        .select_from(MeterReading)
        .where(
            MeterReading.pv_system_id == system_id,
            MeterReading.meter == meter,
        )
    )
    if (count or 0) + len(states) > MAX_READINGS:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"at most {MAX_READINGS} readings per meter",
        )
    session.add_all(
        MeterReading(
            pv_system_id=system_id,
            meter=meter,
            read_at=at,
            energy_kwh=energy,
        )
        for at, energy in states.items()
    )


def _merge(stored: States, readings: list[ReadingIn]) -> States:
    """The new readings of one meter, checked against the stored ones."""
    new: States = {}
    for reading in readings:
        at, energy = reading.read_at, reading.energy_kwh
        known = stored.get(at, new.get(at))
        if known is None:
            new[at] = energy
        elif known != energy:
            raise _invalid(f"two different readings at {at.isoformat()}")
    for (_, before), (at, energy) in pairwise(sorted((stored | new).items())):
        if energy < before:
            raise _invalid(f"meter runs backwards at {at.isoformat()}")
    return new


def thinned(system_id: uuid.UUID) -> Select[MeterReading]:
    """Readings in the order of their times, without most of those on days
    with many. The newest of each meter is always there."""
    day = func.date(
        func.timezone(LOCAL_TIME.key, MeterReading.read_at), type_=Date
    )
    of_day = (MeterReading.meter, day)
    ranked = (
        select(
            MeterReading.id,
            func.count().over(partition_by=of_day).label("in_day"),
            func.row_number()
            .over(partition_by=of_day, order_by=MeterReading.read_at)
            .label("place"),
            func.row_number()
            .over(
                partition_by=MeterReading.meter,
                order_by=MeterReading.read_at.desc(),
            )
            .label("from_newest"),
        )
        .where(MeterReading.pv_system_id == system_id)
        .subquery()
    )
    return (
        select(MeterReading)
        .join(ranked, ranked.c.id == MeterReading.id)
        .where(
            or_(
                ranked.c.in_day <= MAX_PER_DAY,
                ranked.c.place == 1,
                ranked.c.from_newest == 1,
            )
        )
        .order_by(MeterReading.read_at, MeterReading.meter)
    )


@router.get("", response_model=list[ReadingOut])
def list_readings(
    system_id: uuid.UUID, user: CurrentUser, session: DbSession
) -> list[MeterReading]:
    get_system(session, user, system_id)
    return list(session.scalars(thinned(system_id)))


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
        new = _merge(
            states_around(session, system_id, meter, readings), readings
        )
        add_states(session, system_id, meter, new)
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
