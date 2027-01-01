"""Metered and computed energy per hour of a day:
/api/me/pv-systems/{id}/day-curve."""

import uuid
from datetime import date, datetime, timedelta

import numpy as np
from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import Date, func, select
from sqlalchemy.orm import Session

from mein_sonnenstrom.api.auth import CurrentUser
from mein_sonnenstrom.api.calibration import (
    cached_calibration,
    modules_of,
    weather_location,
)
from mein_sonnenstrom.api.consumer_sources import (
    SourcesById,
    household_mix,
    sources_of,
)
from mein_sonnenstrom.api.consumers import (
    consumer_energy,
    consumer_states,
    consumers_of,
)
from mein_sonnenstrom.api.db import DbSession
from mein_sonnenstrom.api.electricity_prices import (
    base_price_of,
    price_on,
    prices_of,
)
from mein_sonnenstrom.api.energy import (
    LOCAL_TIME,
    MAX_GAP,
    energy_between,
    hour_bounds,
    midnight,
)
from mein_sonnenstrom.api.feed_in_tariffs import tariffs_of
from mein_sonnenstrom.api.models import Meter, MeterReading, PvSystem
from mein_sonnenstrom.api.open_meteo import Source
from mein_sonnenstrom.api.pv_model import Weather, potential, power
from mein_sonnenstrom.api.pv_systems import get_system

router = APIRouter(prefix="/pv-systems/{system_id}/day-curve")

# readings of the production meter that make a day worth showing: a device
# sends them, people do not read meters that often
MIN_READINGS = 12


class Hour(BaseModel):
    start: datetime
    # None where something is missing
    metered_kwh: float | None
    # the other two meters, for what the household consumed
    feed_in_kwh: float | None
    grid_import_kwh: float | None
    battery_charge_kwh: float | None
    battery_discharge_kwh: float | None
    # single consumers by their ID, see consumer_energy()
    consumers_kwh: dict[uuid.UUID, float | None]
    # and where that came from, as far as known
    consumers_sources: SourcesById
    # of a kWh from the grid
    energy_price_ct: float | None
    # for a kWh fed in
    feed_in_tariff_ct: float | None
    # for a kWh produced, but not fed in
    own_use_tariff_ct: float | None
    # with the weather that came: satellite data, some days later
    computed_kwh: float | None
    # with the forecast of the day before
    forecast_kwh: float | None


class ConsumerName(BaseModel):
    id: uuid.UUID
    name: str


class DayCurve(BaseModel):
    day: date
    # the nearest days with many readings
    previous_day: date | None
    next_day: date | None
    # the oldest and the newest of them
    first_day: date
    last_day: date
    # without the battery's energy the consumption would be wrong then
    has_battery: bool
    # all of the PV system, the oldest first, so that the order stays
    consumers: list[ConsumerName]
    # of the whole day
    base_price_eur: float | None
    # local hours: 23 or 25 on the days summer time starts or ends
    hours: list[Hour]


def days_with_readings(session: Session, system_id: uuid.UUID) -> list[date]:
    day = func.date(
        func.timezone(LOCAL_TIME.key, MeterReading.read_at), type_=Date
    )
    return [
        found
        for found in session.scalars(
            select(day)
            .where(
                MeterReading.pv_system_id == system_id,
                MeterReading.meter == Meter.PRODUCTION,
            )
            .group_by(day)
            .having(func.count() >= MIN_READINGS)
            .order_by(day)
        )
        if isinstance(found, date)
    ]


def meter_states(
    session: Session,
    system_id: uuid.UUID,
    meter: Meter,
    start: datetime,
    end: datetime,
) -> list[tuple[datetime, float]]:
    """The readings in this time and the nearest ones around it."""
    columns = select(MeterReading.read_at, MeterReading.energy_kwh).where(
        MeterReading.pv_system_id == system_id,
        MeterReading.meter == meter,
    )
    at = MeterReading.read_at
    queries = (
        columns.where(at < start).order_by(at.desc()).limit(1),
        columns.where(at.between(start, end)),
        columns.where(at > end).order_by(at).limit(1),
    )
    return sorted(tuple(row) for q in queries for row in session.execute(q))


def battery_since(session: Session, system_id: uuid.UUID) -> datetime | None:
    """The first reading of a battery; None without one."""
    return session.scalar(
        select(func.min(MeterReading.read_at)).where(
            MeterReading.pv_system_id == system_id,
            MeterReading.meter.in_(
                (Meter.BATTERY_CHARGE, Meter.BATTERY_DISCHARGE)
            ),
        )
    )


def computed_energy(
    session: Session,
    system: PvSystem,
    source: Source,
    bounds: list[datetime],
) -> list[float | None]:
    """Per hour; None where the weather is missing."""
    place = weather_location(session, system)
    if place is None or not system.arrays:
        return [None] * (len(bounds) - 1)
    calibration, weather = cached_calibration(session, system, place, source)
    ends = np.array([b.timestamp() for b in bounds[1:]])
    index = np.searchsorted(weather.ends_at, ends)
    index = np.minimum(index, max(len(weather.ends_at) - 1, 0))
    found = (
        weather.ends_at[index] == ends
        if len(weather.ends_at)
        else np.zeros(len(ends), bool)
    )
    if not found.any():
        return [None] * len(ends)
    rows = index[found]
    hours = Weather(*(column[rows] for column in vars(weather).values()))
    kw = power(
        potential(hours, modules_of(system), place.latitude, place.longitude),
        calibration.parameters,
        system.inverter_power_kw,
    )
    values: list[float | None] = [None] * len(ends)
    for i, value in zip(np.flatnonzero(found), kw, strict=True):
        values[i] = round(float(value), 3)
    return values


@router.get("")
def read_day_curve(
    system_id: uuid.UUID,
    user: CurrentUser,
    session: DbSession,
    day: date | None = None,
) -> DayCurve | None:
    """Without `day` the newest one with many readings, else the nearest one
    to `day` (the earlier of two); None if there is none."""
    system = get_system(session, user, system_id)
    days = days_with_readings(session, system_id)
    if not days:
        return None
    if day is None:
        day = days[-1]
    else:
        wanted = day
        day = min(days, key=lambda found: abs(found - wanted))
    at = days.index(day)
    bounds = hour_bounds(midnight(day), midnight(day + timedelta(days=1)))
    metered = {
        meter: energy_between(
            meter_states(session, system_id, meter, bounds[0], bounds[-1]),
            bounds,
            MAX_GAP,
        )
        for meter in Meter
    }
    consumers = consumers_of(session, system_id)
    used = {
        c.id: consumer_energy(
            consumer_states(session, c.id, bounds[0], bounds[-1]), bounds
        )
        for c in consumers
    }
    price = price_on(prices_of(session, system_id), day)
    tariff = price_on(tariffs_of(session, system_id), day)
    since = battery_since(session, system_id)
    mix = household_mix(metered.__getitem__, bounds, since)
    computed = computed_energy(session, system, Source.SATELLITE, bounds)
    forecast = computed_energy(session, system, Source.DAY_AHEAD, bounds)
    return DayCurve(
        day=day,
        previous_day=days[at - 1] if at > 0 else None,
        next_day=days[at + 1] if at + 1 < len(days) else None,
        first_day=days[0],
        last_day=days[-1],
        has_battery=since is not None and since < bounds[-1],
        consumers=[ConsumerName(id=c.id, name=c.name) for c in consumers],
        base_price_eur=base_price_of(price, day),
        hours=[
            Hour(
                start=start,
                metered_kwh=m,
                feed_in_kwh=fed,
                grid_import_kwh=taken,
                battery_charge_kwh=charged,
                battery_discharge_kwh=discharged,
                consumers_kwh={
                    consumer: energy[i] for consumer, energy in used.items()
                },
                consumers_sources={
                    consumer: sources_of([energy[i]], [mix[i]])
                    for consumer, energy in used.items()
                },
                energy_price_ct=price.energy_price_ct if price else None,
                feed_in_tariff_ct=tariff.energy_price_ct if tariff else None,
                own_use_tariff_ct=tariff.own_use_price_ct if tariff else None,
                computed_kwh=c,
                forecast_kwh=f,
            )
            for i, start, m, fed, taken, charged, discharged, c, f in zip(
                range(len(bounds) - 1),
                bounds,
                metered[Meter.PRODUCTION],
                metered[Meter.FEED_IN],
                metered[Meter.GRID_IMPORT],
                metered[Meter.BATTERY_CHARGE],
                metered[Meter.BATTERY_DISCHARGE],
                computed,
                forecast,
                strict=False,
            )
        ],
    )
