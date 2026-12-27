"""Metered and computed energy per day of a month:
/api/me/pv-systems/{id}/month-curve."""

import uuid
from datetime import date, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from mein_sonnenstrom.api.auth import CurrentUser
from mein_sonnenstrom.api.day_curve import (
    battery_since,
    computed_energy,
    days_with_readings,
    hour_bounds,
    metered_energy,
    midnight,
)
from mein_sonnenstrom.api.db import DbSession
from mein_sonnenstrom.api.models import Meter, MeterReading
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
    # with the weather that came: satellite data, some days later
    computed_kwh: float | None
    # with the forecasts of the days before
    forecast_kwh: float | None


class MonthCurve(BaseModel):
    # yyyy-mm
    month: str
    # all with a day with many readings, in the order of time
    months: list[str]
    has_battery: bool
    # the newest day with readings counts until then, if it is in this month
    # and not complete
    until: datetime | None
    # all days of the month
    days: list[Day]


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
    count = ((first + timedelta(days=31)).replace(day=1) - first).days
    days = [first + timedelta(days=i) for i in range(count)]
    bounds = [midnight(first + timedelta(days=i)) for i in range(count + 1)]

    ends = bounds[1:]
    until = None
    if found[-1] in days:
        i = days.index(found[-1])
        ends[i] = _newest_common_hour(
            session, system_id, bounds[i], bounds[i + 1]
        )
        if ends[i] < bounds[i + 1]:
            until = ends[i]

    since = battery_since(session, system_id)

    def metered(meter: Meter) -> list[float | None]:
        values = metered_energy(session, system_id, meter, bounds, MAX_GAP)
        if until is not None:
            i = ends.index(until)
            values[i] = (
                metered_energy(
                    session, system_id, meter, [bounds[i], until], MAX_GAP
                )[0]
                if until > bounds[i]
                else None
            )
        if meter in (Meter.BATTERY_CHARGE, Meter.BATTERY_DISCHARGE):
            # nothing went through it before there was one
            return [
                0 if since is not None and end <= since else value
                for value, end in zip(values, ends, strict=True)
            ]
        return values

    hours = hour_bounds(bounds[0], bounds[-1])

    def computed(source: Source) -> list[float | None]:
        values = computed_energy(session, system, source, hours)
        return [
            _sum(values[hours.index(start) : hours.index(end)])
            for start, end in zip(bounds, ends, strict=False)
        ]

    columns = zip(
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
    return MonthCurve(
        month=month,
        months=months,
        has_battery=since is not None and since < bounds[-1],
        until=until,
        days=[
            Day(
                day=day,
                metered_kwh=produced,
                feed_in_kwh=fed,
                grid_import_kwh=taken,
                battery_charge_kwh=charged,
                battery_discharge_kwh=discharged,
                computed_kwh=c,
                forecast_kwh=f,
            )
            for day, produced, fed, taken, charged, discharged, c, f in columns
        ],
    )
