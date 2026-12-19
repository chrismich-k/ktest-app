"""Lookup of solar units in the MaStR: /api/me/mastr-units/{number}.

The last known state of every unit that was looked up is kept in table
mastr_unit: as a cache, and as reference for the arrays taken over from it.
It never changes what users entered themselves.
"""

import threading
import time
from collections import defaultdict, deque
from datetime import UTC, date, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, status
from pydantic import BaseModel, ConfigDict, computed_field
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from mein_sonnenstrom.api import mastr
from mein_sonnenstrom.api.auth import CurrentUser
from mein_sonnenstrom.api.db import DbSession
from mein_sonnenstrom.api.models import MastrUnit

router = APIRouter(prefix="/mastr-units")

NUMBER_PATTERN = r"^SEE[0-9]{12}$"

CACHE = timedelta(hours=1)

# Requests to the MaStR per hour. Its quota is 100,000 per day, and
# exceeding that on several days can end in a permanent ban.
WINDOW_SECONDS = 3600
MAX_PER_USER = 30
MAX_TOTAL = 1000

AZIMUTHS = {
    "Nord": 0,
    "NordOst": 45,
    "Ost": 90,
    "SuedOst": 135,
    "Sued": 180,
    "SuedWest": 225,
    "West": 270,
    "NordWest": 315,
}

# The MaStR only knows ranges: lowest and highest tilt of each.
# "Nachgefuehrt" (tracking) is missing in both: no fixed angle.
TILTS = {
    "Unter5": (0, 5),
    "Grad5Bis20": (5, 20),
    "Grad21Bis40": (20, 40),
    "Grad41Bis60": (40, 60),
    "Grad61Bis89": (60, 90),
    "Grad90": (90, 90),
}


class MastrArea(BaseModel):
    """Modules with the same direction, as far as the MaStR knows it."""

    azimuth_deg: float | None
    tilt_min_deg: float | None
    tilt_max_deg: float | None


class MastrUnitOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    mastr_number: str
    changed_on: date | None
    operating_status: str | None
    postal_code: str | None
    commissioned_on: date | None
    gross_power_kwp: float
    net_power_kw: float | None
    inverter_power_kw: float | None
    module_count: int | None
    main_direction: str | None
    main_tilt: str | None
    secondary_direction: str | None
    secondary_tilt: str | None
    fetched_at: datetime

    @computed_field
    @property
    def areas(self) -> list[MastrArea]:
        """Main and secondary direction; "OstWest" counts as two. How the
        power is divided between several is not in the MaStR."""
        areas = []
        for direction, tilt in (
            (self.main_direction, self.main_tilt),
            (self.secondary_direction, self.secondary_tilt),
        ):
            # there is always a first area, maybe without details
            if areas and direction is None:
                continue
            low, high = TILTS.get(tilt or "", (None, None))
            for part in (
                ("Ost", "West") if direction == "OstWest" else (direction,)
            ):
                area = MastrArea(
                    azimuth_deg=AZIMUTHS.get(part or ""),
                    tilt_min_deg=low,
                    tilt_max_deg=high,
                )
                if area not in areas:
                    areas.append(area)
        return areas


class _Limiter:
    """Sliding window in memory: the API runs as a single process."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._all: deque[tuple[float, str]] = deque()
        self._per_user: defaultdict[str, int] = defaultdict(int)

    def allow(self, user: str) -> bool:
        now = time.monotonic()
        with self._lock:
            while self._all and self._all[0][0] <= now - WINDOW_SECONDS:
                _, old = self._all.popleft()
                self._per_user[old] -= 1
                if self._per_user[old] == 0:
                    del self._per_user[old]
            if (
                len(self._all) >= MAX_TOTAL
                or self._per_user.get(user, 0) >= MAX_PER_USER
            ):
                return False
            self._all.append((now, user))
            self._per_user[user] += 1
            return True


_limiter = _Limiter()


def _store(session: Session, unit: mastr.Unit) -> None:
    values = {**vars(unit), "fetched_at": datetime.now(UTC)}
    session.execute(
        insert(MastrUnit)
        .values(values)
        .on_conflict_do_update(
            index_elements=[MastrUnit.mastr_number], set_=values
        )
    )
    session.commit()


@router.get("/{number}", response_model=MastrUnitOut)
def read_unit(
    number: Annotated[str, Path(pattern=NUMBER_PATTERN)],
    user: CurrentUser,
    session: DbSession,
) -> MastrUnit:
    known = session.get(MastrUnit, number)
    if known and known.fetched_at > datetime.now(UTC) - CACHE:
        return known
    # gives the connection back to the pool while waiting for the MaStR
    session.rollback()

    if not _limiter.allow(user.sub):
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS, "too many MaStR lookups"
        )
    try:
        unit = mastr.fetch_unit(number)
    except mastr.MastrUnavailable as e:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "MaStR unavailable"
        ) from e
    if unit is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "no solar unit with this number"
        )
    _store(session, unit)
    return session.get_one(MastrUnit, number)
