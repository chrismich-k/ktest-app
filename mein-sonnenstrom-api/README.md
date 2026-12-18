# meinSonnenstrom API

FastAPI service of meinSonnenstrom, served under `/api` (OpenAPI docs at
`/api/docs`). Logged-in users maintain the data of their PV systems here.

## Login

The API never sees a password or a session cookie. In the cluster:

- the app's own oauth2-proxy runs the OpenID Connect login against the
  app's Keycloak realm and keeps the tokens in an encrypted, host-only
  session cookie (the browser never sees a token)
- an Ingress for `/api/me` uses it as Traefik forwardAuth middleware, which
  passes the user's access token on in `X-Auth-Request-Access-Token`
- the API validates that token itself (signature against the realm's
  JWKS, issuer, audience, expiry, see `auth.py`); the user's ID is `sub`

`/api/health` and later public endpoints need no login.

Since the login is a cookie, writing requests below `/api/me` must carry the
app's own `Origin` (`MEIN_SONNENSTROM_API_ORIGIN`), see `csrf.py`.

## Database

Postgres (CloudNativePG in the cluster) with SQLAlchemy: `pv_system` belongs
to a user (`owner_sub`), `pv_array` holds its module areas, each with its own
tilt and azimuth (0 = north, 90 = east, 180 = south).

Migrations (Alembic, `src/mein_sonnenstrom/api/migrations`) run as init
container before the API starts:

```sh
uv run --env-file .env python -m mein_sonnenstrom.api.migrate
```

After a change in `models.py` create one and review it:

```sh
uv run --env-file .env alembic revision --autogenerate --rev-id 0002 -m "..."
```

During a rollout the old version still runs on the new schema, so first only
add columns, and drop old ones in a later release.

## Setup

```sh
cd mein-sonnenstrom-api
uv sync
cp .env.example .env   # fill in the MEIN_SONNENSTROM_API_* values
docker run -d --name mein-sonnenstrom-db -p 127.0.0.1:5432:5432 \
  -e POSTGRES_USER=app -e POSTGRES_PASSWORD=app postgres:18-alpine
```

All `MEIN_SONNENSTROM_API_*` variables are required (no defaults); the
server refuses to start if one is missing.

## Run locally

```sh
uv run --env-file .env uvicorn mein_sonnenstrom.api.main:app --reload --port 8001
```

Without oauth2-proxy, call `/api/me` with a token from the realm in the
`X-Auth-Request-Access-Token` header.

## Endpoints

- `GET /api/health`: liveness
- `GET /api/me`: the logged-in user (`sub`, `username`, `email`, `name`);
  401 when not logged in
- `GET|POST /api/me/pv-systems`, `PUT|DELETE /api/me/pv-systems/{id}`: the
  user's PV systems with their arrays; somebody else's answer 404. `PUT`
  replaces the whole PV system: arrays missing in the list are deleted.

## Checks

```sh
uv run ruff format && uv run ruff check && uv run ty check
```
