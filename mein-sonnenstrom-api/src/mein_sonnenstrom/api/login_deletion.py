"""Where users delete their login: /api/login-deletion redirects there.

Keycloak does it itself (its action "delete_account"): the user logs in,
confirms and is gone. So the API needs no rights over the users of the
realm. The app's data is not known to Keycloak and must be deleted before.

The page comes here through the logout of oauth2-proxy, therefore without a
login. Otherwise the old session would go on for some minutes and could
store new data of a user who no longer exists.
"""

import base64
import secrets
from urllib.parse import urlencode

from fastapi import APIRouter, status
from fastapi.responses import RedirectResponse

from mein_sonnenstrom.api.auth import AUDIENCE, ISSUER
from mein_sonnenstrom.api.csrf import ORIGIN

router = APIRouter(prefix="/login-deletion")


@router.get(
    "",
    status_code=status.HTTP_303_SEE_OTHER,
    response_class=RedirectResponse,
)
def delete_login() -> RedirectResponse:
    # The realm demands PKCE. Nobody knows the verifier of this challenge:
    # the code that comes back if the user cancels is good for nothing.
    challenge = base64.urlsafe_b64encode(secrets.token_bytes(32))
    query = {
        "client_id": AUDIENCE,
        "response_type": "code",
        "scope": "openid",
        # after cancelling; must be among the client's redirect URIs
        "redirect_uri": f"{ORIGIN}/meine-anlage",
        "code_challenge_method": "S256",
        "code_challenge": challenge.decode().rstrip("="),
        "kc_action": "delete_account",
    }
    return RedirectResponse(
        f"{ISSUER}/protocol/openid-connect/auth?{urlencode(query)}",
        status.HTTP_303_SEE_OTHER,
        headers={"Cache-Control": "no-store"},
    )
