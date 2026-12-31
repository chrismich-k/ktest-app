"""What devices send, and where they left off: /api/device/meter-readings
and /api/device/consumer-readings, with a device key."""

import uuid
from bisect import bisect_left
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
)
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from mein_sonnenstrom.api.consumers import consumers_of
from mein_sonnenstrom.api.db import DbSession
from mein_sonnenstrom.api.device_keys import DeviceSystem
from mein_sonnenstrom.api.meter_readings import (
    MAX_PER_REQUEST,
    MAX_READINGS,
    ReadingIn,
    ReadingsIn,
    StateIn,
    States,
    add_states,
    states_around,
)
from mein_sonnenstrom.api.models import (
    Consumer,
    ConsumerReading,
    Meter,
    MeterReading,
    PvSystem,
)

router = APIRouter(prefix="/device")

MAX_BYTES = 2_000_000
# Modules briefly exceed their rated power in cold air and at cloud edges.
MAX_POWER = 1.3
# more than a house connection or its battery delivers, to notice misread
# values
MAX_OTHER_KW = 100
# for rounding and meters that are not read in the same second
TOLERANCE_KWH = 1.0
MAX_CONSUMERS = 20  # per PV system


async def _read_body[T: BaseModel](request: Request, model: type[T]) -> T:
    """Reads the body only after the key was checked, and not endlessly: this
    endpoint is open to the internet."""
    body = bytearray()
    async for chunk in request.stream():
        body += chunk
        if len(body) > MAX_BYTES:
            raise HTTPException(
                status.HTTP_413_CONTENT_TOO_LARGE, "too many readings at once"
            )
    try:
        return model.model_validate_json(bytes(body))
    except ValidationError as e:
        raise RequestValidationError(
            # without the input: it may be anything, even binary
            e.errors(
                include_url=False, include_context=False, include_input=False
            )
        ) from e


async def _meter_readings(request: Request, _: DeviceSystem) -> ReadingsIn:
    return await _read_body(request, ReadingsIn)


class ConsumerReadingsIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    # what the device measures at the moment
    name: Annotated[str, Field(min_length=1, max_length=100)]
    readings: Annotated[
        list[StateIn], Field(min_length=1, max_length=MAX_PER_REQUEST)
    ]


async def _consumer_readings(
    request: Request, _: DeviceSystem
) -> ConsumerReadingsIn:
    return await _read_body(request, ConsumerReadingsIn)


class Received(BaseModel):
    added: int
    unchanged: int
    # do not fit the stored readings, no use sending them again
    rejected: int


def _is_possible(
    before: tuple, after: tuple, max_power_kw: float | None
) -> bool:
    energy = after[1] - before[1]
    hours = (after[0] - before[0]).total_seconds() / 3600
    return energy >= 0 and (
        max_power_kw is None or energy <= max_power_kw * hours + TOLERANCE_KWH
    )


def _accept(
    stored: States, readings: list[ReadingIn], max_power_kw: float | None
) -> tuple[States, int]:
    """New readings that fit in between the others, and how many do not.
    Unlike an import by a user, one misread value must neither stop those
    after it nor make them look wrong."""
    states = sorted(stored.items())
    new: States = {}
    rejected = 0
    for reading in sorted(readings, key=lambda r: r.read_at):
        state = (reading.read_at, reading.energy_kwh)
        i = bisect_left(states, reading.read_at, key=lambda s: s[0])
        if i < len(states) and states[i][0] == state[0]:
            rejected += states[i][1] != state[1]
        elif (i == 0 or _is_possible(states[i - 1], state, max_power_kw)) and (
            i == len(states) or _is_possible(state, states[i], max_power_kw)
        ):
            states.insert(i, state)
            new[reading.read_at] = reading.energy_kwh
        else:
            rejected += 1
    return new, rejected


@router.post("/meter-readings")
def receive_readings(
    system_id: DeviceSystem,
    data: Annotated[ReadingsIn, Depends(_meter_readings)],
    session: DbSession,
) -> Received:
    system = session.get(PvSystem, system_id, with_for_update=True)
    if system is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "PV system not found")
    peak_power = sum(a.peak_power_kwp for a in system.arrays)
    max_pv_power = MAX_POWER * peak_power if peak_power else None
    added = rejected = 0
    for meter in Meter:
        readings = [r for r in data.readings if r.meter == meter]
        if not readings:
            continue
        new, not_fitting = _accept(
            states_around(session, system_id, meter, readings),
            readings,
            max_pv_power
            if meter in (Meter.PRODUCTION, Meter.FEED_IN)
            else MAX_OTHER_KW,
        )
        add_states(session, system_id, meter, new)
        added += len(new)
        rejected += not_fitting
    session.commit()
    return Received(
        added=added,
        unchanged=len(data.readings) - added - rejected,
        rejected=rejected,
    )


def _consumer(session: Session, system_id: uuid.UUID, name: str) -> Consumer:
    """The one with this name, a new one if there is none."""
    known = consumers_of(session, system_id)
    for consumer in known:
        if consumer.name == name:
            return consumer
    if len(known) >= MAX_CONSUMERS:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"at most {MAX_CONSUMERS} consumers per PV system",
        )
    consumer = Consumer(pv_system_id=system_id, name=name)
    session.add(consumer)
    session.flush()  # for its ID
    return consumer


@router.post("/consumer-readings")
def receive_consumer_readings(
    system_id: DeviceSystem,
    data: Annotated[ConsumerReadingsIn, Depends(_consumer_readings)],
    session: DbSession,
) -> Received:
    """Counters may start again at zero, so any state is accepted; rejected
    is only a second, different one for the same time."""
    # locked: a parallel request must not add the same consumer or reading
    if session.get(PvSystem, system_id, with_for_update=True) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "PV system not found")
    consumer = _consumer(session, system_id, data.name)
    of_consumer = ConsumerReading.consumer_id == consumer.id
    times = [r.read_at for r in data.readings]
    known: States = {
        row.read_at: row.energy_kwh
        for row in session.execute(
            select(ConsumerReading.read_at, ConsumerReading.energy_kwh).where(
                of_consumer,
                ConsumerReading.read_at.between(min(times), max(times)),
            )
        )
    }
    added = rejected = 0
    for at, energy in ((r.read_at, r.energy_kwh) for r in data.readings):
        if at in known:
            rejected += known[at] != energy
            continue
        known[at] = energy
        session.add(
            ConsumerReading(
                consumer_id=consumer.id, read_at=at, energy_kwh=energy
            )
        )
        added += 1
    session.flush()
    count = session.scalar(
        select(func.count()).select_from(ConsumerReading).where(of_consumer)
    )
    if (count or 0) > MAX_READINGS:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"at most {MAX_READINGS} readings per consumer",
        )
    session.commit()
    return Received(
        added=added,
        unchanged=len(data.readings) - added - rejected,
        rejected=rejected,
    )


class LastReading(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    meter: Meter
    read_at: datetime
    energy_kwh: float


@router.get("/meter-readings/last", response_model=list[LastReading])
def last_readings(
    system_id: DeviceSystem,
    session: DbSession,
    until: AwareDatetime | None = None,
) -> list[MeterReading]:
    """The newest reading of each meter that has one, or the newest up to
    `until`. So a device can continue without a memory of its own."""
    readings = []
    for meter in Meter:
        query = select(MeterReading).where(
            MeterReading.pv_system_id == system_id,
            MeterReading.meter == meter,
        )
        if until is not None:
            query = query.where(MeterReading.read_at <= until)
        newest = session.scalar(
            query.order_by(MeterReading.read_at.desc()).limit(1)
        )
        if newest is not None:
            readings.append(newest)
    return readings
