"""meinSonnenstrom API, served under /api.

- /api/health and other public endpoints: no login
- /api/device...: for devices with a key of their own (device_keys.py)
- /api/me...: only for logged-in users (see auth.py); in the cluster an
  Ingress with the oauth2-proxy middleware covers exactly this prefix
"""

from fastapi import APIRouter, Depends, FastAPI

from mein_sonnenstrom.api import (
    comparison,
    consumers,
    day_curve,
    device,
    device_keys,
    electricity_prices,
    export,
    feed_in_tariffs,
    forecast,
    locations,
    login_deletion,
    mastr_units,
    meter_readings,
    month_curve,
    pv_systems,
    year_curve,
)
from mein_sonnenstrom.api.auth import CurrentUser, User
from mein_sonnenstrom.api.csrf import require_own_origin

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
me = APIRouter(prefix="/me", dependencies=[Depends(require_own_origin)])


@me.get("")
def read_me(user: CurrentUser) -> User:
    return user


me.include_router(pv_systems.router)
me.include_router(meter_readings.router)
me.include_router(consumers.router)
me.include_router(electricity_prices.router)
me.include_router(feed_in_tariffs.router)
me.include_router(device_keys.router)
me.include_router(forecast.router)
me.include_router(comparison.router)
me.include_router(day_curve.router)
me.include_router(month_curve.router)
me.include_router(year_curve.router)
me.include_router(mastr_units.router)
me.include_router(export.router)
api.include_router(locations.router)
api.include_router(device.router)
api.include_router(login_deletion.router)
api.include_router(me)
app.include_router(api)
