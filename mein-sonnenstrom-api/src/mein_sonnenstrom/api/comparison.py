"""Metered and computed energy: /api/me/pv-systems/{id}/comparison."""

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter
from pydantic import BaseModel

from mein_sonnenstrom.api.auth import CurrentUser
from mein_sonnenstrom.api.calibration import (
    cached_calibration,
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
    # None: no weather yet, which follows some days later
    computed_kwh: float | None
    is_unusual: bool
    # nothing was metered: left out of the calibration
    is_outage: bool


class Comparison(BaseModel):
    is_calibrated: bool
    factor: float
    shading_deg: float
    typical_error: float | None
    periods: list[PeriodOut]


@router.get("")
def read_comparison(
    system_id: uuid.UUID, user: CurrentUser, session: DbSession
) -> Comparison | None:
    """None as long as there is nothing to compare."""
    system = get_system(session, user, system_id)
    place = weather_location(session, system)
    if place is None:
        return None
    result, _ = cached_calibration(session, system, place, Source.SATELLITE)
    if not any(p.computed_kwh is not None for p in result.periods):
        return None
    compared = [
        PeriodOut(
            start=datetime.fromtimestamp(p.start, UTC),
            end=datetime.fromtimestamp(p.end, UTC),
            metered_kwh=round(p.metered_kwh, 2),
            computed_kwh=(
                None if p.computed_kwh is None else round(p.computed_kwh, 2)
            ),
            is_unusual=p.is_unusual,
            is_outage=p.is_outage,
        )
        for p in result.periods
    ]
    return Comparison(
        is_calibrated=result.is_calibrated,
        factor=round(result.parameters.factor, 3),
        shading_deg=result.parameters.shading_deg,
        typical_error=result.typical_error,
        periods=compared,
    )
