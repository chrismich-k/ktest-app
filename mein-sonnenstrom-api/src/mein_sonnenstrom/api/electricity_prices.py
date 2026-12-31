"""What electricity from the grid costs the household:
/api/me/pv-systems/{id}/electricity-prices.

A price is valid from a local day on until the next one starts, so there are
no gaps or overlaps; before the first one the price is unknown.
"""

import uuid
from calendar import isleap
from datetime import date
from typing import Annotated, Protocol

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from mein_sonnenstrom.api.auth import CurrentUser
from mein_sonnenstrom.api.db import DbSession
from mein_sonnenstrom.api.models import ElectricityPrice
from mein_sonnenstrom.api.pv_systems import get_system

router = APIRouter(prefix="/pv-systems/{system_id}/electricity-prices")

MAX_PRICES = 100


class PriceIn(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    energy_price_ct: Annotated[float, Field(ge=0, le=500)]
    base_price_eur_per_year: Annotated[float, Field(ge=0, le=10_000)]


class PriceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    valid_from: date
    # per kWh
    energy_price_ct: float
    base_price_eur_per_year: float


def prices_of(session: Session, system_id: uuid.UUID) -> list[PriceOut]:
    """In the order of their time."""
    return [
        PriceOut.model_validate(price)
        for price in session.scalars(
            select(ElectricityPrice)
            .where(ElectricityPrice.pv_system_id == system_id)
            .order_by(ElectricityPrice.valid_from)
        )
    ]


class HasStart(Protocol):
    valid_from: date


def price_on[T: HasStart](prices: list[T], day: date) -> T | None:
    """The one valid on this day, of a list in the order of their time."""
    started = [price for price in prices if price.valid_from <= day]
    return started[-1] if started else None


def base_price_of(price: PriceOut | None, day: date) -> float | None:
    """The day's share of the base price of its year, in euros."""
    if price is None:
        return None
    days = 366 if isleap(day.year) else 365
    return round(price.base_price_eur_per_year / days, 5)


@router.get("")
def list_prices(
    system_id: uuid.UUID, user: CurrentUser, session: DbSession
) -> list[PriceOut]:
    get_system(session, user, system_id)
    return prices_of(session, system_id)


@router.put("/{valid_from}")
def save_price(
    system_id: uuid.UUID,
    valid_from: date,
    price: PriceIn,
    user: CurrentUser,
    session: DbSession,
) -> PriceOut:
    """Adds a price, or changes the one that starts on this day."""
    get_system(session, user, system_id)
    stored = session.get(ElectricityPrice, (system_id, valid_from))
    if stored is None:
        if len(prices_of(session, system_id)) >= MAX_PRICES:
            raise HTTPException(status.HTTP_409_CONFLICT, "too many prices")
        stored = ElectricityPrice(
            pv_system_id=system_id, valid_from=valid_from
        )
        session.add(stored)
    stored.energy_price_ct = price.energy_price_ct
    stored.base_price_eur_per_year = price.base_price_eur_per_year
    session.commit()
    return PriceOut.model_validate(stored)


@router.delete("/{valid_from}", status_code=status.HTTP_204_NO_CONTENT)
def delete_price(
    system_id: uuid.UUID,
    valid_from: date,
    user: CurrentUser,
    session: DbSession,
) -> None:
    """The one before it is valid for its time, too, then."""
    get_system(session, user, system_id)
    price = session.get(ElectricityPrice, (system_id, valid_from))
    if price is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "price not found")
    session.delete(price)
    session.commit()
