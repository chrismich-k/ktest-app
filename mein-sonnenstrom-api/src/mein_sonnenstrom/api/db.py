"""Postgres access: engine, session per request."""

import os
from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends
from sqlalchemy import create_engine, make_url
from sqlalchemy.orm import Session

# libpq URL (postgresql://user:password@host:5432/db), as in key "uri" of
# the Secret CloudNativePG creates for an app database
URL = make_url(os.environ["MEIN_SONNENSTROM_API_DATABASE_URL"]).set(
    drivername="postgresql+psycopg"
)

# pre_ping: replace connections that died with a database restart
engine = create_engine(URL, pool_pre_ping=True)


def get_session() -> Iterator[Session]:
    with Session(engine) as session:
        yield session


DbSession = Annotated[Session, Depends(get_session)]
