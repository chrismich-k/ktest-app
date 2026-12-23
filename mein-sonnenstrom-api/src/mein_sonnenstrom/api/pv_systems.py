"""PV systems of the logged-in user: /api/me/pv-systems.

Every query filters by the user's ID, so somebody else's PV system is
reported as not found (404), never as forbidden.
"""

import uuid
from datetime import date, datetime
from typing import Annotated, Self

from fastapi import APIRouter, HTTPException, status
from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    computed_field,
    model_validator,
)
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from mein_sonnenstrom.api.auth import CurrentUser, User
from mein_sonnenstrom.api.db import DbSession
from mein_sonnenstrom.api.locations import (
    DIGITS,
    LATITUDES,
    LONGITUDES,
    Location,
    areas_of,
)
from mein_sonnenstrom.api.mastr_units import NUMBER_PATTERN, MastrUnitOut
from mein_sonnenstrom.api.models import MastrUnit, PvArray, PvSystem

router = APIRouter(prefix="/pv-systems")

MAX_SYSTEMS = 20
MAX_ARRAYS = 20


def _not_in_future(value: date) -> date:
    if value > date.today():
        raise ValueError("must not be in the future")
    return value


# rounded like the columns, so that the checks below see the stored value
def _round(digits: int) -> AfterValidator:
    return AfterValidator(lambda value: round(value, digits))


Name = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=100,
        # no control characters; Postgres rejects NUL
        pattern=r"^[^\x00-\x1f\x7f]*$",
    ),
]
Power = Annotated[
    float,
    Field(ge=0.001, le=1_000_000, allow_inf_nan=False),
    _round(3),
]


class ArrayIn(BaseModel):
    # ID of an existing array to change; without it a new one is added
    id: uuid.UUID | None = None
    name: Name
    peak_power_kwp: Power
    tilt_deg: Annotated[float, Field(ge=0, le=90), _round(1)] | None = None
    # 360 is stored as 0 (north)
    azimuth_deg: (
        Annotated[
            float,
            Field(ge=0, le=360),
            AfterValidator(lambda value: round(value, 1) % 360),
        ]
        | None
    ) = None
    # unit in the MaStR, must have been looked up before (mastr_units.py)
    mastr_number: (
        Annotated[str, StringConstraints(pattern=NUMBER_PATTERN)] | None
    ) = None


class SystemIn(BaseModel):
    name: Name
    postal_code: (
        Annotated[str, StringConstraints(pattern=r"^[0-9]{5}$")] | None
    ) = None
    # one of the postcode's municipalities (locations.py)
    municipality_key: str | None = None
    # both or none; without them the postcode's area counts
    latitude: (
        Annotated[
            float, Field(ge=LATITUDES[0], le=LATITUDES[1]), _round(DIGITS)
        ]
        | None
    ) = None
    longitude: (
        Annotated[
            float, Field(ge=LONGITUDES[0], le=LONGITUDES[1]), _round(DIGITS)
        ]
        | None
    ) = None
    commissioned_on: Annotated[date, AfterValidator(_not_in_future)] | None = (
        None
    )
    inverter_power_kw: Power | None = None
    # the complete list: existing arrays missing here are deleted
    arrays: Annotated[list[ArrayIn], Field(max_length=MAX_ARRAYS)]

    @model_validator(mode="after")
    def _check_location(self) -> Self:
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("latitude and longitude belong together")
        # dropped, not rejected: a stored key can vanish with a new version of
        # the data, and the PV system must stay editable
        if not any(
            area.municipality_key == self.municipality_key
            for area in areas_of(self.postal_code or "")
        ):
            self.municipality_key = None
        return self


class ArrayOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    peak_power_kwp: float
    tilt_deg: float | None
    azimuth_deg: float | None
    mastr_number: str | None


class SystemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    postal_code: str | None
    municipality_key: str | None
    latitude: float | None
    longitude: float | None
    # what follows from the fields above
    location: Location | None
    commissioned_on: date | None
    inverter_power_kw: float | None
    arrays: list[ArrayOut]
    # for comparison only: the user's own data always counts
    mastr_units: list[MastrUnitOut]
    created_at: datetime
    updated_at: datetime

    @computed_field
    @property
    def gross_power_kwp(self) -> float:
        """MaStR "Bruttoleistung": rated power of all modules."""
        return round(sum(a.peak_power_kwp for a in self.arrays), 3)

    @computed_field
    @property
    def net_power_kw(self) -> float | None:
        """MaStR "Nettonennleistung": the smaller of modules and inverters."""
        if self.inverter_power_kw is None or not self.arrays:
            return None
        return min(self.gross_power_kwp, self.inverter_power_kw)


def get_system(
    session: Session, user: User, system_id: uuid.UUID, *, lock: bool = False
) -> PvSystem:
    query = select(PvSystem).where(
        PvSystem.id == system_id, PvSystem.owner_sub == user.sub
    )
    system = session.scalar(query.with_for_update() if lock else query)
    if system is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "PV system not found")
    return system


def _mastr_units(session: Session, data: SystemIn) -> dict[str, MastrUnit]:
    numbers = {a.mastr_number for a in data.arrays if a.mastr_number}
    units = {
        unit.mastr_number: unit
        for unit in session.scalars(
            select(MastrUnit).where(MastrUnit.mastr_number.in_(numbers))
        )
    }
    if unknown := numbers - units.keys():
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            f"unknown MaStR units {sorted(unknown)}",
        )
    return units


def _apply(session: Session, system: PvSystem, data: SystemIn) -> None:
    units = _mastr_units(session, data)
    system.name = data.name
    system.postal_code = data.postal_code
    system.municipality_key = data.municipality_key
    system.latitude = data.latitude
    system.longitude = data.longitude
    system.commissioned_on = data.commissioned_on
    system.inverter_power_kw = data.inverter_power_kw

    existing = {array.id: array for array in system.arrays}
    arrays = []
    for position, item in enumerate(data.arrays):
        if item.id is None:
            array = PvArray()
        else:
            # pop: an ID listed twice is unknown the second time
            found = existing.pop(item.id, None)
            if found is None:
                raise HTTPException(
                    status.HTTP_422_UNPROCESSABLE_CONTENT,
                    f"unknown array {item.id}",
                )
            array = found
        array.position = position
        array.name = item.name
        array.peak_power_kwp = item.peak_power_kwp
        array.tilt_deg = item.tilt_deg
        array.azimuth_deg = item.azimuth_deg
        array.mastr_unit = (
            units[item.mastr_number] if item.mastr_number else None
        )
        arrays.append(array)
    system.arrays = arrays


@router.get("", response_model=list[SystemOut])
def list_systems(user: CurrentUser, session: DbSession) -> list[PvSystem]:
    return list(
        session.scalars(
            select(PvSystem)
            .where(PvSystem.owner_sub == user.sub)
            .order_by(PvSystem.created_at, PvSystem.id)
        )
    )


@router.post("", response_model=SystemOut, status_code=status.HTTP_201_CREATED)
def create_system(
    data: SystemIn, user: CurrentUser, session: DbSession
) -> PvSystem:
    count = session.scalar(
        select(func.count())
        .select_from(PvSystem)
        .where(PvSystem.owner_sub == user.sub)
    )
    if (count or 0) >= MAX_SYSTEMS:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"at most {MAX_SYSTEMS} PV systems per user",
        )
    system = PvSystem(owner_sub=user.sub)
    _apply(session, system, data)
    session.add(system)
    session.commit()
    return system


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
def delete_all_systems(user: CurrentUser, session: DbSession) -> None:
    """Everything stored about the user: readings and device keys belong to
    a PV system and go with it (ON DELETE CASCADE). The login stays."""
    session.execute(delete(PvSystem).where(PvSystem.owner_sub == user.sub))
    session.commit()


@router.put("/{system_id}", response_model=SystemOut)
def update_system(
    system_id: uuid.UUID,
    data: SystemIn,
    user: CurrentUser,
    session: DbSession,
) -> PvSystem:
    system = get_system(session, user, system_id)
    _apply(session, system, data)
    # set here, not with onupdate: also when only the arrays changed
    system.updated_at = func.now()
    session.commit()
    return system


@router.delete("/{system_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_system(
    system_id: uuid.UUID, user: CurrentUser, session: DbSession
) -> None:
    session.delete(get_system(session, user, system_id))
    session.commit()
