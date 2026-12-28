"""Keys for devices that send meter readings without a user's login.

A key belongs to one PV system. All it can do is add readings to it and get
the last ones, to continue from there.
The owner sees it once; only its hash is stored. A plain hash is enough, as
the key is random and too long to guess.
"""

import hashlib
import secrets
import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from mein_sonnenstrom.api.auth import CurrentUser
from mein_sonnenstrom.api.db import DbSession
from mein_sonnenstrom.api.models import DeviceKey
from mein_sonnenstrom.api.pv_systems import get_system

router = APIRouter(prefix="/pv-systems/{system_id}/device-keys")

# recognizable for people and secret scanners
PREFIX = "msk_"
MAX_KEYS = 10  # per PV system


def _hash(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


class DeviceKeyIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: Annotated[str, Field(min_length=1, max_length=100)]


class DeviceKeyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    created_at: datetime
    last_used_at: datetime | None


class NewDeviceKey(BaseModel):
    id: uuid.UUID
    key: str


def keys_of(session: Session, system_id: uuid.UUID) -> list[DeviceKey]:
    return list(
        session.scalars(
            select(DeviceKey)
            .where(DeviceKey.pv_system_id == system_id)
            .order_by(DeviceKey.created_at, DeviceKey.id)
        )
    )


@router.get("", response_model=list[DeviceKeyOut])
def list_device_keys(
    system_id: uuid.UUID, user: CurrentUser, session: DbSession
) -> list[DeviceKey]:
    get_system(session, user, system_id)
    return keys_of(session, system_id)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_device_key(
    system_id: uuid.UUID,
    data: DeviceKeyIn,
    user: CurrentUser,
    session: DbSession,
) -> NewDeviceKey:
    # locked: two requests at once must not both be the last one allowed
    get_system(session, user, system_id, lock=True)
    if len(keys_of(session, system_id)) >= MAX_KEYS:
        raise HTTPException(
            status.HTTP_409_CONFLICT, f"at most {MAX_KEYS} keys per PV system"
        )
    key = PREFIX + secrets.token_urlsafe(32)
    stored = DeviceKey(
        pv_system_id=system_id, name=data.name, key_hash=_hash(key)
    )
    session.add(stored)
    session.commit()
    return NewDeviceKey(id=stored.id, key=key)


@router.delete("/{key_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_device_key(
    system_id: uuid.UUID,
    key_id: uuid.UUID,
    user: CurrentUser,
    session: DbSession,
) -> None:
    get_system(session, user, system_id)
    key = session.get(DeviceKey, key_id)
    if key is None or key.pv_system_id != system_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "device key not found")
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
