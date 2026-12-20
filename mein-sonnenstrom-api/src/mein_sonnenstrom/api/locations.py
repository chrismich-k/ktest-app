"""Where a PV system is, as exactly as the weather needs it.

Coordinates are rounded to two decimals (about 1 km): finer than any weather
model, and an exact position would be the owner's home address.
"""

import csv
from collections import defaultdict
from dataclasses import dataclass
from functools import cache
from importlib.resources import files
from typing import Annotated

from fastapi import APIRouter, Path
from pydantic import BaseModel, ConfigDict

DIGITS = 2

# a box around Germany; also catches latitude and longitude mixed up
LATITUDES = (47.2, 55.1)
LONGITUDES = (5.8, 15.1)

router = APIRouter(prefix="/postal-codes")


@dataclass(frozen=True)
class Area:
    """The part of a postcode area that lies in one municipality."""

    municipality_key: str
    municipality: str
    latitude: float
    longitude: float


@cache
def _areas() -> dict[str, list[Area]]:
    areas = defaultdict(list)
    path = files("mein_sonnenstrom.api") / "data" / "postal_code_areas.csv"
    with path.open(encoding="utf-8") as file:
        rows = sorted(csv.DictReader(file), key=lambda r: -float(r["share"]))
    for row in rows:
        areas[row["postal_code"]].append(
            Area(
                municipality_key=row["municipality_key"],
                municipality=row["municipality"],
                latitude=round(float(row["latitude"]), DIGITS),
                longitude=round(float(row["longitude"]), DIGITS),
            )
        )
    return dict(areas)


def areas_of(postal_code: str) -> list[Area]:
    """Largest first; empty for postcodes without an area, e.g. of PO boxes."""
    return _areas().get(postal_code, [])


class Location(BaseModel):
    latitude: float
    longitude: float
    # None: the owner's own coordinates
    municipality: str | None = None
    # the postcode has several municipalities and the owner chose none
    is_assumed: bool = False


def locate(
    postal_code: str | None,
    municipality_key: str | None,
    latitude: float | None,
    longitude: float | None,
) -> Location | None:
    """Own coordinates first, then the middle of the chosen municipality's
    part of the postcode area, then that of the largest part."""
    if latitude is not None and longitude is not None:
        return Location(latitude=latitude, longitude=longitude)
    areas = areas_of(postal_code) if postal_code else []
    if not areas:
        return None
    chosen = next(
        (a for a in areas if a.municipality_key == municipality_key), None
    )
    area = chosen or areas[0]
    return Location(
        latitude=area.latitude,
        longitude=area.longitude,
        municipality=area.municipality,
        is_assumed=chosen is None and len(areas) > 1,
    )


class MunicipalityOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    municipality_key: str
    municipality: str


@router.get(
    "/{postal_code}/municipalities", response_model=list[MunicipalityOut]
)
def list_municipalities(
    postal_code: Annotated[str, Path(pattern=r"^[0-9]{5}$")],
) -> list[Area]:
    """Public data, no login needed."""
    return areas_of(postal_code)
