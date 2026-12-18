"""CSRF protection of the writing endpoints.

The login is a cookie (oauth2-proxy), which a browser also sends along with
requests other sites trigger. SameSite=Lax does not cover other hosts of
the same domain, so every writing request must come from the app's own
origin: browsers always send "Origin" with those and scripts cannot forge
it.
"""

import os

from fastapi import HTTPException, Request, status

ORIGIN = os.environ["MEIN_SONNENSTROM_API_ORIGIN"]

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def require_own_origin(request: Request) -> None:
    if request.method in SAFE_METHODS:
        return
    if request.headers.get("origin") != ORIGIN:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "request from a foreign origin"
        )
