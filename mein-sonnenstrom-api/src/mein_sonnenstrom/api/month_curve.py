"""Metered and computed energy per day of a month:
/api/me/pv-systems/{id}/month-curve."""

import uuid
from collections.abc import Callable
from datetime import date, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from mein_sonnenstrom.api.auth import CurrentUser
from mein_sonnenstrom.api.consumer_sources import (
    Sources,
    SourcesById,
    household_mix,
    sources_of,
)
from mein_sonnenstrom.api.consumers import (
    consumer_energy,
    consumer_states,
    consumers_of,
)
from mein_sonnenstrom.api.day_curve import (
    ConsumerName,
    battery_since,
    computed_energy,
    days_with_readings,
    meter_states,
)
from mein_sonnenstrom.api.db import DbSession
from mein_sonnenstrom.api.electricity_prices import (
    base_price_of,
    price_on,
    prices_of,
)
from mein_sonnenstrom.api.energy import energy_between, hour_bounds, midnight
from mein_sonnenstrom.api.feed_in_tariffs import tariffs_of
from mein_sonnenstrom.api.models import Meter, MeterReading, PvSystem
from mein_sonnenstrom.api.open_meteo import Source
from mein_sonnenstrom.api.pv_systems import get_system

router = APIRouter(prefix="/pv-systems/{system_id}/month-curve")

# around midnight; longer than for an hour, as it matters less for a day
MAX_GAP = timedelta(hours=3)


class Day(BaseModel):
    day: date
    # None where something is missing
    metered_kwh: float | None
    feed_in_kwh: float | None
    grid_import_kwh: float | None
    battery_charge_kwh: float | None
    battery_discharge_kwh: float | None
    # single consumers by their ID, see consumer_energy()
    consumers_kwh: dict[uuid.UUID, float | None]
    # and where that came from, as far as known: the sum of its hours
    consumers_sources: SourcesById
    # of a kWh from the grid
    energy_price_ct: float | None
    # for a kWh fed in
    feed_in_tariff_ct: float | None
    # for a kWh produced, but not fed in
    own_use_tariff_ct: float | None
    base_price_eur: float | None
    # with the weather that came: satellite data, some days later
    computed_kwh: float | None
    # with the forecasts of the days before
    forecast_kwh: float | None


class Days(BaseModel):
    """What the curves of a month and of a year have in common."""

    has_battery: bool
    # all of the PV system, the oldest first, so that the order stays
    consumers: list[ConsumerName]
    # the newest day with readings counts until then, if it is one of these
    # and not complete
    until: datetime | None
    # all days of the month or year
    days: list[Day]


class MonthCurve(Days):
    # yyyy-mm
    month: str
    # all with a day with many readings, in the order of time
    months: list[str]


def _newest_common_hour(
    session: Session, system_id: uuid.UUID, start: datetime, end: datetime
) -> datetime:
    """Full hour until which all meters read since `start` have readings, at
    most `end`."""
    newest = session.scalars(
        select(func.max(MeterReading.read_at))
        .where(
            MeterReading.pv_system_id == system_id,
            MeterReading.read_at > start,
        )
        .group_by(MeterReading.meter)
    )
    common = min([end, *(at for at in newest if at is not None)])
    return start + (common - start) // timedelta(hours=1) * timedelta(hours=1)


def _sum(values: list[float | None]) -> float | None:
    known = [value for value in values if value is not None]
    if not known or len(known) < len(values):
        return None
    return round(sum(known), 3)


def read_days(
    session: Session, system: PvSystem, first: date, end: date, newest: date
) -> Days:
    """All days from `first` to the one before `end`; `newest` is the newest
    one with many readings."""
    system_id = system.id
    count = (end - first).days
    days = [first + timedelta(days=i) for i in range(count)]
    bounds = [midnight(first + timedelta(days=i)) for i in range(count + 1)]

    ends = bounds[1:]
    until = None
    if first <= newest < end:
        i = days.index(newest)
        ends[i] = _newest_common_hour(
            session, system_id, bounds[i], bounds[i + 1]
        )
        if ends[i] < bounds[i + 1]:
            until = ends[i]

    since = battery_since(session, system_id)

    def per_day(
        energy: Callable[[list[datetime]], list[float | None]],
    ) -> list[float | None]:
        values = energy(bounds)
        if until is not None:
            i = ends.index(until)
            values[i] = (
                energy([bounds[i], until])[0] if until > bounds[i] else None
            )
        return values

    states = {
        meter: meter_states(session, system_id, meter, bounds[0], bounds[-1])
        for meter in Meter
    }

    def metered(meter: Meter) -> list[float | None]:
        values = per_day(lambda b: energy_between(states[meter], b, MAX_GAP))
        if meter in (Meter.BATTERY_CHARGE, Meter.BATTERY_DISCHARGE):
            # nothing went through it before there was one
            return [
                0 if since is not None and end <= since else value
                for value, end in zip(values, ends, strict=True)
            ]
        return values

    consumers = consumers_of(session, system_id)
    readings_of = {
        c.id: consumer_states(session, c.id, bounds[0], bounds[-1])
        for c in consumers
    }

    def used(consumer_id: uuid.UUID) -> list[float | None]:
        readings = readings_of[consumer_id]
        return per_day(lambda b: consumer_energy(readings, b, MAX_GAP))

    energy_of = {c.id: used(c.id) for c in consumers}

    hours = hour_bounds(bounds[0], bounds[-1])
    index = {hour: i for i, hour in enumerate(hours)}
    # the hours of each day, up to the one it counts until
    parts = [
        slice(index[start], index[end])
        for start, end in zip(bounds, ends, strict=False)
    ]

    def sources() -> dict[uuid.UUID, list[Sources | None]]:
        if not any(readings_of.values()):
            return {c.id: [None] * count for c in consumers}
        mix = household_mix(
            lambda meter: energy_between(states[meter], hours), hours, since
        )
        found = {}
        for consumer_id, readings in readings_of.items():
            energy = consumer_energy(readings, hours)
            found[consumer_id] = [
                sources_of(energy[part], mix[part]) for part in parts
            ]
        return found

    sources_by_id = sources()

    all_prices = prices_of(session, system_id)
    valid = [price_on(all_prices, day) for day in days]
    prices = [price.energy_price_ct if price else None for price in valid]
    base_prices = [
        base_price_of(price, day)
        for price, day in zip(valid, days, strict=True)
    ]
    all_tariffs = tariffs_of(session, system_id)
    paid = [price_on(all_tariffs, day) for day in days]
    tariffs = [tariff.energy_price_ct if tariff else None for tariff in paid]
    own_use_tariffs = [t.own_use_price_ct if t else None for t in paid]

    def computed(source: Source) -> list[float | None]:
        values = computed_energy(session, system, source, hours)
        return [_sum(values[part]) for part in parts]

    columns = zip(
        range(count),
        days,
        metered(Meter.PRODUCTION),
        metered(Meter.FEED_IN),
        metered(Meter.GRID_IMPORT),
        metered(Meter.BATTERY_CHARGE),
        metered(Meter.BATTERY_DISCHARGE),
        computed(Source.SATELLITE),
        computed(Source.DAY_AHEAD),
        strict=True,
    )
    return Days(
        has_battery=since is not None and since < bounds[-1],
        consumers=[ConsumerName(id=c.id, name=c.name) for c in consumers],
        until=until,
        days=[
            Day(
                day=day,
                metered_kwh=made,
                feed_in_kwh=fed,
                grid_import_kwh=taken,
                battery_charge_kwh=charged,
                battery_discharge_kwh=out,
                consumers_kwh={
                    consumer: energy[i]
                    for consumer, energy in energy_of.items()
                },
                consumers_sources={
                    consumer: per_day[i]
                    for consumer, per_day in sources_by_id.items()
                },
                energy_price_ct=prices[i],
                feed_in_tariff_ct=tariffs[i],
                own_use_tariff_ct=own_use_tariffs[i],
                base_price_eur=base_prices[i],
                computed_kwh=c,
                forecast_kwh=f,
            )
            for i, day, made, fed, taken, charged, out, c, f in columns
        ],
    )


@router.get("")
def read_month_curve(
    system_id: uuid.UUID,
    user: CurrentUser,
    session: DbSession,
    month: Annotated[
        str | None, Query(pattern=r"^20\d\d-(0[1-9]|1[0-2])$")
    ] = None,
) -> MonthCurve | None:
    """Without `month`, or if it has no day with many readings, the newest
    one that has; None if there is none."""
    system = get_system(session, user, system_id)
    found = days_with_readings(session, system_id)
    if not found:
        return None
    months = sorted({f"{day:%Y-%m}" for day in found})
    if month not in months:
        month = months[-1]
    first = date.fromisoformat(f"{month}-01")
    # the 32nd day is always in the next month
    end = (first + timedelta(days=31)).replace(day=1)
    days = read_days(session, system, first, end, found[-1])
    return MonthCurve(month=month, months=months, **dict(days))
