"""Weather forecast for a PV system: /api/me/pv-systems/{id}/forecast."""

import uuid
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import select

from mein_sonnenstrom.api.auth import CurrentUser
from mein_sonnenstrom.api.db import DbSession
from mein_sonnenstrom.api.models import WeatherHour, WeatherLocation
from mein_sonnenstrom.api.open_meteo import Source
from mein_sonnenstrom.api.pv_systems import get_system

router = APIRouter(prefix="/pv-systems/{system_id}/forecast")

LOCAL_TIME = ZoneInfo("Europe/Berlin")


class Day(BaseModel):
    day: date
    # global radiation on a horizontal square metre
    irradiation_kwh_m2: float
    temperature_min: float
    temperature_max: float


class Forecast(BaseModel):
    # None: not loaded yet, the next run of update_weather.py does
    updated_at: datetime | None
    # from today on, only complete days
    days: list[Day]


def _days(hours: list[WeatherHour], today: date) -> list[Day]:
    by_day: dict[date, list[WeatherHour]] = {}
    for hour in hours:
        middle = hour.ends_at - timedelta(minutes=30)
        day = middle.astimezone(LOCAL_TIME).date()
        by_day.setdefault(day, []).append(hour)
    return [
        Day(
            day=day,
            irradiation_kwh_m2=round(
                sum(h.global_horizontal for h in of_day) / 1000, 2
            ),
            temperature_min=min(h.temperature for h in of_day),
            temperature_max=max(h.temperature for h in of_day),
        )
        for day, of_day in sorted(by_day.items())
        # 23 hours: the day summer time starts
        if day >= today and len(of_day) >= 23
    ]


@router.get("")
def read_forecast(
    system_id: uuid.UUID, user: CurrentUser, session: DbSession
) -> Forecast:
    location = get_system(session, user, system_id).location
    if location is None:
        return Forecast(updated_at=None, days=[])
    place = session.scalar(
        select(WeatherLocation).where(
            WeatherLocation.latitude == location.latitude,
            WeatherLocation.longitude == location.longitude,
        )
    )
    if place is None:
        return Forecast(updated_at=None, days=[])
    now = datetime.now(LOCAL_TIME)
    hours = session.scalars(
        select(WeatherHour)
        .where(
            WeatherHour.location_id == place.id,
            WeatherHour.source == Source.FORECAST,
            WeatherHour.ends_at > now - timedelta(days=2),
        )
        .order_by(WeatherHour.ends_at)
    )
    return Forecast(
        updated_at=place.forecast_updated_at,
        days=_days(list(hours), now.date()),
    )
