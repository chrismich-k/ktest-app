"""Login check for the /api/me endpoints.

In the cluster, Traefik's forwardAuth middleware (the app's oauth2-proxy)
guards /api/me and copies the user's access token into the
X-Auth-Request-Access-Token header. The API still validates the token
(signature, issuer, audience, expiry) instead of trusting the header: a
request that bypasses the proxy gains nothing.
"""

import json
import os
import urllib.error
import urllib.request
from functools import cache
from typing import Annotated

import jwt
from fastapi import Depends, Header, HTTPException, status
from pydantic import BaseModel

ISSUER = os.environ["MEIN_SONNENSTROM_API_OIDC_ISSUER"]
AUDIENCE = os.environ["MEIN_SONNENSTROM_API_OIDC_AUDIENCE"]

# Keycloak signs with RS256 by default; never accept "none" or HMAC
ALGORITHMS = ["RS256"]


class User(BaseModel):
    # stable Keycloak user ID: the key for everything a user owns
    sub: str
    username: str | None = None
    email: str | None = None
    name: str | None = None


@cache
def _jwks_client() -> jwt.PyJWKClient:
    # not cached if it raises, so a failed discovery is retried next time
    url = f"{ISSUER}/.well-known/openid-configuration"
    with urllib.request.urlopen(url, timeout=10) as response:
        jwks_uri = json.load(response)["jwks_uri"]
    # caches the key set; refetches it for an unknown key ID (rotation)
    return jwt.PyJWKClient(jwks_uri, lifespan=300, timeout=10)


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def current_user(
    x_auth_request_access_token: Annotated[str | None, Header()] = None,
) -> User:
    token = x_auth_request_access_token
    if not token:
        raise _unauthorized("not logged in")
    try:
        signing_key = _jwks_client().get_signing_key_from_jwt(token)
    except (jwt.PyJWKClientConnectionError, urllib.error.URLError) as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="login provider unreachable",
        ) from e
    except jwt.PyJWTError as e:
        raise _unauthorized("invalid token") from e
    try:
        claims = jwt.decode(
            token,
            signing_key.key,
            algorithms=ALGORITHMS,
            audience=AUDIENCE,
            issuer=ISSUER,
            options={"require": ["exp", "iat", "iss", "aud", "sub"]},
        )
    except jwt.PyJWTError as e:
        raise _unauthorized("invalid token") from e
    return User(
        sub=claims["sub"],
        username=claims.get("preferred_username"),
        email=claims.get("email"),
        name=claims.get("name"),
    )


CurrentUser = Annotated[User, Depends(current_user)]
