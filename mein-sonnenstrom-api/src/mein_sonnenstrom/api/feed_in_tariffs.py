"""What the grid operator pays for energy fed in:
/api/me/pv-systems/{id}/feed-in-tariffs.

Valid from a local day on until the next one starts, like the prices in
electricity_prices.py. A list of its own, since both change independently.

PV systems commissioned from 2009 to March 2012 are also paid for energy used
in the house itself (section 33 (2) EEG 2009): what was produced, but not fed
in. Until June 2010 there is one price. Later ones have two, depending on the
share of a year's production; this is not modelled, their owners can enter
the average.
"""

import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from mein_sonnenstrom.api.auth import CurrentUser
from mein_sonnenstrom.api.db import DbSession
from mein_sonnenstrom.api.electricity_prices import MAX_PRICES
from mein_sonnenstrom.api.models import FeedInTariff
from mein_sonnenstrom.api.pv_systems import get_system

router = APIRouter(prefix="/pv-systems/{system_id}/feed-in-tariffs")


class TariffIn(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    energy_price_ct: Annotated[float, Field(ge=0, le=500)]
    own_use_price_ct: Annotated[float | None, Field(ge=0, le=500)] = None


class TariffOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    valid_from: date
    # per kWh
    energy_price_ct: float
    own_use_price_ct: float | None


def tariffs_of(session: Session, system_id: uuid.UUID) -> list[TariffOut]:
    """In the order of their time."""
    return [
        TariffOut.model_validate(tariff)
        for tariff in session.scalars(
            select(FeedInTariff)
            .where(FeedInTariff.pv_system_id == system_id)
            .order_by(FeedInTariff.valid_from)
        )
    ]


@router.get("")
def list_tariffs(
    system_id: uuid.UUID, user: CurrentUser, session: DbSession
) -> list[TariffOut]:
    get_system(session, user, system_id)
    return tariffs_of(session, system_id)


@router.put("/{valid_from}")
def save_tariff(
    system_id: uuid.UUID,
    valid_from: date,
    tariff: TariffIn,
    user: CurrentUser,
    session: DbSession,
) -> TariffOut:
    """Adds a tariff, or changes the one that starts on this day."""
    get_system(session, user, system_id)
    stored = session.get(FeedInTariff, (system_id, valid_from))
    if stored is None:
        if len(tariffs_of(session, system_id)) >= MAX_PRICES:
            raise HTTPException(status.HTTP_409_CONFLICT, "too many tariffs")
        stored = FeedInTariff(pv_system_id=system_id, valid_from=valid_from)
        session.add(stored)
    stored.energy_price_ct = tariff.energy_price_ct
    stored.own_use_price_ct = tariff.own_use_price_ct
    session.commit()
    return TariffOut.model_validate(stored)


@router.delete("/{valid_from}", status_code=status.HTTP_204_NO_CONTENT)
def delete_tariff(
    system_id: uuid.UUID,
    valid_from: date,
    user: CurrentUser,
    session: DbSession,
) -> None:
    """The one before it is valid for its time, too, then."""
    get_system(session, user, system_id)
    tariff = session.get(FeedInTariff, (system_id, valid_from))
    if tariff is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "tariff not found")
    session.delete(tariff)
    session.commit()
