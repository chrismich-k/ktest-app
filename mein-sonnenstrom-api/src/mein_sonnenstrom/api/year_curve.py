"""Metered and computed energy per day of a year:
/api/me/pv-systems/{id}/year-curve.

Days and not months, so that the page sums them up in the same way as those of
a month: only days with readings of all meters, each with its own prices.
"""

import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query

from mein_sonnenstrom.api.auth import CurrentUser
from mein_sonnenstrom.api.day_curve import days_with_readings
from mein_sonnenstrom.api.db import DbSession
from mein_sonnenstrom.api.month_curve import Days, read_days
from mein_sonnenstrom.api.pv_systems import get_system

router = APIRouter(prefix="/pv-systems/{system_id}/year-curve")


class YearCurve(Days):
    year: int
    # all with a day with many readings, in the order of time
    years: list[int]
    # yyyy-mm: those of this year with such a day
    months: list[str]


@router.get("")
def read_year_curve(
    system_id: uuid.UUID,
    user: CurrentUser,
    session: DbSession,
    year: Annotated[int | None, Query(ge=2000, le=2099)] = None,
) -> YearCurve | None:
    """Without `year`, or if it has no day with many readings, the newest one
    that has; None if there is none."""
    system = get_system(session, user, system_id)
    found = days_with_readings(session, system_id)
    if not found:
        return None
    years = sorted({day.year for day in found})
    if year not in years:
        year = years[-1]
    days = read_days(
        session, system, date(year, 1, 1), date(year + 1, 1, 1), found[-1]
    )
    return YearCurve(
        year=year,
        years=years,
        months=sorted({f"{day:%Y-%m}" for day in found if day.year == year}),
        **dict(days),
    )
