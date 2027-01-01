"""Consumers with a meter of their own, e.g. a metering plug:
/api/me/pv-systems/{id}/consumers.

Their energy is a part of what the household uses, wherever it came from (the
roof, the battery or the grid), so it is never added to the other meters.

The device says with each reading which consumer it measures; a new name
makes a new consumer. Its counter may start again at zero, so readings are
stored as they come and only `without_resets` makes a steady counter of them.
"""

import uuid
from datetime import UTC, datetime, timedelta
from itertools import pairwise

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from mein_sonnenstrom.api.auth import CurrentUser
from mein_sonnenstrom.api.db import DbSession
from mein_sonnenstrom.api.energy import (
    LOCAL_TIME,
    MAX_GAP,
    energy_between,
    midnight,
)
from mein_sonnenstrom.api.models import Consumer, ConsumerReading
from mein_sonnenstrom.api.pv_systems import get_system

router = APIRouter(prefix="/pv-systems/{system_id}/consumers")

# more than a wallbox needs; a counter that rises faster is another one
MAX_KW = 25
TOLERANCE_KWH = 0.1

type State = tuple[datetime, float]


def _used(before: State, after: State) -> float:
    """Energy between two readings of a counter that may have been reset."""
    hours = (after[0] - before[0]).total_seconds() / 3600
    if after[1] >= before[1]:
        energy = after[1] - before[1]
    elif after[1] < before[1] / 2:
        # started again at zero; what was used just before that is lost
        energy = after[1]
    else:
        # only a bit lower: a power cut before the device saved its counter
        energy = 0.0
    # too much for the time: the plug was replaced or measured something else
    return energy if energy <= MAX_KW * hours + TOLERANCE_KWH else 0.0


def without_resets(states: list[State]) -> list[State]:
    """The same times with a counter that never falls, from zero on."""
    total = 0.0
    steady = [(at, total) for at, _ in states[:1]]
    for before, after in pairwise(states):
        total += _used(before, after)
        steady.append((after[0], total))
    return steady


class ConsumerOut(BaseModel):
    id: uuid.UUID
    name: str
    # as the device sent it
    last_read_at: datetime | None
    last_energy_kwh: float | None
    # on the day of the last reading; None if readings are missing
    last_day_kwh: float | None


def consumers_of(session: Session, system_id: uuid.UUID) -> list[Consumer]:
    return list(
        session.scalars(
            select(Consumer)
            .where(Consumer.pv_system_id == system_id)
            .order_by(Consumer.created_at, Consumer.name)
        )
    )


def consumer_states(
    session: Session, consumer_id: uuid.UUID, start: datetime, end: datetime
) -> list[State]:
    """The readings in this time and the nearest ones around it, as a counter
    that never falls."""
    at = ConsumerReading.read_at
    readings = select(at, ConsumerReading.energy_kwh).where(
        ConsumerReading.consumer_id == consumer_id
    )
    queries = (
        readings.where(at < start).order_by(at.desc()).limit(1),
        readings.where(at.between(start, end)),
        readings.where(at > end).order_by(at).limit(1),
    )
    return without_resets(
        sorted(
            (row.read_at.astimezone(UTC), row.energy_kwh)
            for query in queries
            for row in session.execute(query)
        )
    )


def consumer_energy(
    states: list[State],
    bounds: list[datetime],
    max_gap: timedelta = MAX_GAP,
) -> list[float | None]:
    """Between each two of the bounds. What the consumer used before its first
    or after its last reading is unknown, so there only the measured part
    counts; None without any, or where readings are missing in between."""
    if not states:
        return [None] * (len(bounds) - 1)
    measured = [min(max(b, states[0][0]), states[-1][0]) for b in bounds]
    energy = energy_between(states, measured, max_gap)
    return [
        value if start < end else None
        for value, (start, end) in zip(energy, pairwise(measured), strict=True)
    ]


def _describe(session: Session, consumer: Consumer) -> ConsumerOut:
    at = ConsumerReading.read_at
    readings = select(at, ConsumerReading.energy_kwh).where(
        ConsumerReading.consumer_id == consumer.id
    )
    last = session.execute(readings.order_by(at.desc()).limit(1)).first()
    if last is None:
        return ConsumerOut(
            id=consumer.id,
            name=consumer.name,
            last_read_at=None,
            last_energy_kwh=None,
            last_day_kwh=None,
        )
    start = midnight(last.read_at.astimezone(LOCAL_TIME).date())
    before = readings.where(at < start).order_by(at.desc()).limit(1)
    states = sorted(
        (row.read_at.astimezone(UTC), row.energy_kwh)
        for query in (before, readings.where(at >= start))
        for row in session.execute(query)
    )
    # the first day counts from its first reading on
    start = max(start, states[0][0])
    return ConsumerOut(
        id=consumer.id,
        name=consumer.name,
        last_read_at=last.read_at,
        last_energy_kwh=last.energy_kwh,
        last_day_kwh=energy_between(
            without_resets(states), [start, states[-1][0]]
        )[0],
    )


@router.get("")
def list_consumers(
    system_id: uuid.UUID, user: CurrentUser, session: DbSession
) -> list[ConsumerOut]:
    get_system(session, user, system_id)
    consumers = consumers_of(session, system_id)
    return [
        _describe(session, c) for c in sorted(consumers, key=lambda c: c.name)
    ]


@router.delete("/{consumer_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_consumer(
    system_id: uuid.UUID,
    consumer_id: uuid.UUID,
    user: CurrentUser,
    session: DbSession,
) -> None:
    """With all of its readings."""
    get_system(session, user, system_id)
    consumer = session.get(Consumer, consumer_id)
    if consumer is None or consumer.pv_system_id != system_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "consumer not found")
    session.delete(consumer)
    session.commit()
