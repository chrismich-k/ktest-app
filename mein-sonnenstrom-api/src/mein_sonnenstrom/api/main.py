"""meinSonnenstrom API, served under /api.

- /api/health and other public endpoints: no login
- /api/me...: only for logged-in users (see auth.py); in the cluster an
  Ingress with the oauth2-proxy middleware covers exactly this prefix
"""

from fastapi import APIRouter, FastAPI

from mein_sonnenstrom.api.auth import CurrentUser, User

app = FastAPI(
    title="meinSonnenstrom API",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
)

api = APIRouter(prefix="/api")


@api.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


# everything a logged-in user reads or changes about their own data
me = APIRouter(prefix="/me")


@me.get("")
def read_me(user: CurrentUser) -> User:
    return user


api.include_router(me)
app.include_router(api)
