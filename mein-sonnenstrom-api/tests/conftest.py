"""Integration tests: requests against the whole app with a real Postgres.
Only Keycloak is replaced, by a signing key made here; the API validates the
tokens as always.

Each run creates its own database next to the one in
MEIN_SONNENSTROM_API_DATABASE_URL and drops it at the end; the configured
database itself is never touched.
"""

import os
import time
import uuid
from collections.abc import Iterator
from typing import Any

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from jwt.algorithms import RSAAlgorithm
from sqlalchemy import create_engine, make_url, text

SERVER = make_url(os.environ["MEIN_SONNENSTROM_API_DATABASE_URL"]).set(
    drivername="postgresql+psycopg"
)
DATABASE = f"test_{uuid.uuid4().hex}"
# before the import of the app, which reads it at once
os.environ["MEIN_SONNENSTROM_API_DATABASE_URL"] = SERVER.set(
    drivername="postgresql", database=DATABASE
).render_as_string(hide_password=False)

from mein_sonnenstrom.api import auth, csrf, db, mastr, migrate  # noqa: E402
from mein_sonnenstrom.api.main import app  # noqa: E402

KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


def make_token(sub: str, key: Any = KEY, **claims: Any) -> str:
    now = int(time.time())
    return jwt.encode(
        {
            "sub": sub,
            "iss": auth.ISSUER,
            "aud": auth.AUDIENCE,
            "iat": now,
            "exp": now + 300,
            **claims,
        },
        key,
        algorithm="RS256",
    )


def client_with(token: str | None) -> TestClient:
    headers = {"Origin": csrf.ORIGIN}
    if token:
        headers["X-Auth-Request-Access-Token"] = token
    return TestClient(app, headers=headers)


@pytest.fixture(scope="session", autouse=True)
def database() -> Iterator[None]:
    server = create_engine(SERVER, isolation_level="AUTOCOMMIT")
    with server.connect() as connection:
        connection.execute(text(f'CREATE DATABASE "{DATABASE}"'))
        try:
            migrate.main()
            yield
        finally:
            db.engine.dispose()
            connection.execute(text(f'DROP DATABASE "{DATABASE}"'))
    server.dispose()


@pytest.fixture(autouse=True)
def no_outside_services(monkeypatch: pytest.MonkeyPatch) -> None:
    class Keys:
        def get_signing_key_from_jwt(self, token: str) -> jwt.PyJWK:
            jwk = RSAAlgorithm.to_jwk(KEY.public_key(), True)
            return jwt.PyJWK({**jwk, "alg": "RS256"})

    def no_mastr(number: str) -> None:
        raise AssertionError("a test must not ask the MaStR")

    monkeypatch.setattr(auth, "_jwks_client", Keys)
    monkeypatch.setattr(mastr, "fetch_unit", no_mastr)


# a new user for each test, so that tests do not see each other's data
@pytest.fixture
def owner() -> TestClient:
    return client_with(make_token(f"owner-{uuid.uuid4()}"))


@pytest.fixture
def stranger() -> TestClient:
    """Logged in as well, but owns nothing."""
    return client_with(make_token(f"stranger-{uuid.uuid4()}"))


@pytest.fixture
def anonymous() -> TestClient:
    return client_with(None)
