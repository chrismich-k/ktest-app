"""Metered and computed energy: /api/me/pv-systems/{id}/comparison."""

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter
from pydantic import BaseModel

from mein_sonnenstrom.api.auth import CurrentUser
from mein_sonnenstrom.api.calibration import (
    calibrate,
    load_periods,
    load_weather,
    weather_location,
)
from mein_sonnenstrom.api.db import DbSession
from mein_sonnenstrom.api.open_meteo import Source
from mein_sonnenstrom.api.pv_systems import get_system

router = APIRouter(prefix="/pv-systems/{system_id}/comparison")


class PeriodOut(BaseModel):
    start: datetime
    end: datetime
    metered_kwh: float
    computed_kwh: float
    is_unusual: bool


class Comparison(BaseModel):
    is_calibrated: bool
    factor: float
    shading_deg: float
    typical_error: float | None
    # only those with weather data, which follows some days later
    periods: list[PeriodOut]


@router.get("")
def read_comparison(
    system_id: uuid.UUID, user: CurrentUser, session: DbSession
) -> Comparison | None:
    """None as long as there is nothing to compare."""
    system = get_system(session, user, system_id)
    periods = load_periods(session, system)
    place = weather_location(session, system)
    if place is None or not periods:
        return None
    weather = load_weather(session, place, Source.SATELLITE)
    result = calibrate(weather, system, place, periods)
    compared = [
        PeriodOut(
            start=datetime.fromtimestamp(p.start, UTC),
            end=datetime.fromtimestamp(p.end, UTC),
            metered_kwh=round(p.metered_kwh, 1),
            computed_kwh=round(p.computed_kwh, 1),
            is_unusual=p.is_unusual,
        )
        for p in result.periods
        if p.computed_kwh is not None
    ]
    if not compared:
        return None
    return Comparison(
        is_calibrated=result.is_calibrated,
        factor=round(result.parameters.factor, 3),
        shading_deg=result.parameters.shading_deg,
        typical_error=result.typical_error,
        periods=compared,
    )
