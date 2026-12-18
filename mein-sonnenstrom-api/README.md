# meinSonnenstrom API

FastAPI service of meinSonnenstrom, served under `/api` (OpenAPI docs at
`/api/docs`). Logged-in users will maintain the data of their PV system
here.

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

## Setup

```sh
cd mein-sonnenstrom-api
uv sync
cp .env.example .env   # fill in the MEIN_SONNENSTROM_API_* values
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

## Checks

```sh
uv run ruff format && uv run ruff check && uv run ty check
```
