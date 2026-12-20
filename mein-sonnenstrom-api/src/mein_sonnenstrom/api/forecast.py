"""Weather and expected energy of the next days:
/api/me/pv-systems/{id}/forecast."""

import uuid
from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

import numpy as np
from fastapi import APIRouter
from pydantic import BaseModel

from mein_sonnenstrom.api.auth import CurrentUser
from mein_sonnenstrom.api.calibration import (
    calibrate,
    load_periods,
    load_weather,
    modules_of,
    weather_location,
)
from mein_sonnenstrom.api.db import DbSession
from mein_sonnenstrom.api.open_meteo import Source
from mein_sonnenstrom.api.pv_model import potential, power
from mein_sonnenstrom.api.pv_systems import get_system

router = APIRouter(prefix="/pv-systems/{system_id}/forecast")

LOCAL_TIME = ZoneInfo("Europe/Berlin")


class Day(BaseModel):
    day: date
    # global radiation on a horizontal square metre
    irradiation_kwh_m2: float
    temperature_min: float
    temperature_max: float
    # None without arrays
    energy_kwh: float | None


class Forecast(BaseModel):
    # None: not loaded yet, the next run of update_weather.py does
    updated_at: datetime | None = None
    # from today on, only complete days
    days: list[Day] = []
    # False: typical values instead of those of this PV system
    is_calibrated: bool = False
    # of periods of up to five weeks, see calibration.py
    typical_error: float | None = None


@router.get("")
def read_forecast(
    system_id: uuid.UUID, user: CurrentUser, session: DbSession
) -> Forecast:
    system = get_system(session, user, system_id)
    place = weather_location(session, system)
    if place is None:
        return Forecast()
    weather = load_weather(session, place, Source.FORECAST)
    calibration = calibrate(
        # the past of what is shown here: forecasts, not measured weather
        load_weather(session, place, Source.DAY_AHEAD),
        system,
        place,
        load_periods(session, system),
    )
    energy = power(
        potential(
            weather, modules_of(system), place.latitude, place.longitude
        ),
        calibration.parameters,
        system.inverter_power_kw,
    )
    # an hour belongs to the day its middle lies in
    day_of = np.array(
        [
            datetime.fromtimestamp(t - 1800, UTC).astimezone(LOCAL_TIME).date()
            for t in weather.ends_at
        ]
    )
    today = datetime.now(LOCAL_TIME).date()
    days = []
    for day in sorted(set(day_of)):
        hours = np.flatnonzero(day_of == day)
        # 23 hours: the day summer time starts
        if day < today or len(hours) < 23:
            continue
        days.append(
            Day(
                day=day,
                irradiation_kwh_m2=round(
                    weather.global_horizontal[hours].sum() / 1000, 2
                ),
                temperature_min=weather.temperature[hours].min(),
                temperature_max=weather.temperature[hours].max(),
                energy_kwh=(
                    round(energy[hours].sum(), 1) if system.arrays else None
                ),
            )
        )
    return Forecast(
        updated_at=place.forecast_updated_at,
        days=days,
        is_calibrated=calibration.is_calibrated,
        typical_error=calibration.typical_error,
    )
