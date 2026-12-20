"""Keys for devices that send meter readings without a user's login.

A key belongs to one PV system and can do nothing but add readings to it.
The owner sees it once; only its hash is stored. A plain hash is enough, as
the key is random and too long to guess.
"""

import hashlib
import secrets
import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func, update

from mein_sonnenstrom.api.auth import CurrentUser
from mein_sonnenstrom.api.db import DbSession
from mein_sonnenstrom.api.models import DeviceKey
from mein_sonnenstrom.api.pv_systems import get_system

router = APIRouter(prefix="/pv-systems/{system_id}/device-key")

# recognizable for people and secret scanners
PREFIX = "msk_"


def _hash(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


class DeviceKeyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    created_at: datetime
    last_used_at: datetime | None


class NewDeviceKey(BaseModel):
    key: str


@router.get("", response_model=DeviceKeyOut | None)
def read_device_key(
    system_id: uuid.UUID, user: CurrentUser, session: DbSession
) -> DeviceKey | None:
    get_system(session, user, system_id)
    return session.get(DeviceKey, system_id)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_device_key(
    system_id: uuid.UUID, user: CurrentUser, session: DbSession
) -> NewDeviceKey:
    """Replaces the PV system's key if it has one."""
    # locked: two requests at once must not both insert
    get_system(session, user, system_id, lock=True)
    if old := session.get(DeviceKey, system_id):
        session.delete(old)
        session.flush()
    key = PREFIX + secrets.token_urlsafe(32)
    session.add(DeviceKey(pv_system_id=system_id, key_hash=_hash(key)))
    session.commit()
    return NewDeviceKey(key=key)


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
def delete_device_key(
    system_id: uuid.UUID, user: CurrentUser, session: DbSession
) -> None:
    get_system(session, user, system_id)
    if key := session.get(DeviceKey, system_id):
        session.delete(key)
        session.commit()


def _system_of_key(
    session: DbSession, authorization: Annotated[str | None, Header()] = None
) -> uuid.UUID:
    scheme, _, key = (authorization or "").partition(" ")
    if scheme.lower() == "bearer" and key.startswith(PREFIX):
        system_id = session.scalar(
            update(DeviceKey)
            .where(DeviceKey.key_hash == _hash(key.strip()))
            .values(last_used_at=func.now())
            .returning(DeviceKey.pv_system_id)
        )
        if system_id:
            session.commit()
            return system_id
    raise HTTPException(
        status.HTTP_401_UNAUTHORIZED,
        "invalid device key",
        headers={"WWW-Authenticate": "Bearer"},
    )


DeviceSystem = Annotated[uuid.UUID, Depends(_system_of_key)]
