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
tilt and azimuth (0 = north, 90 = east, 180 = south). `mastr_unit` is the
last known state of looked-up MaStR units; arrays can refer to one.
`meter_reading` holds the states of a PV system's meters (production and
feed-in) at any points in time; the energy in between is their difference.

Migrations (Alembic, `src/mein_sonnenstrom/api/migrations`) run as init
container before the API starts:

```sh
uv run --env-file .env python -m mein_sonnenstrom.api.migrate
```

After a change in `models.py` create one and review it:

```sh
uv run --env-file .env alembic revision --autogenerate --rev-id 0007 -m "..."
```

During a rollout the old version still runs on the new schema, so first only
add columns, and drop old ones in a later release.

## Devices

A device, e.g. a script that reads a data logger, can send readings itself.
The owner creates a key for each device of the PV system on the page; it is
shown once, only its hash is stored, and all it can do is add readings to
this PV system and get its last ones. `meter` is `production`, `feed_in` (OBIS 2.8.0 of the electricity
meter), `grid_import` (1.8.0), `battery_charge` or `battery_discharge`.

```sh
curl https://<host>/api/device/meter-readings \
  -H "Authorization: Bearer msk_..." -H "Content-Type: application/json" \
  -d '{"readings": [{"meter": "production",
       "read_at": "2026-12-20T10:15:00", "energy_kwh": 12345.6}]}'
```

The answer counts `added`, `unchanged` (already stored) and `rejected`
readings. Rejected ones would let the meter run backwards or need more power
than the modules have (grid import: than a house connection has); unlike an import on the page, they do not stop the
others. So a device can simply send everything it is not sure about again.

A device that has no memory of its own can ask where to continue:
`/api/device/meter-readings/last` answers with the newest reading of each
meter that has one, with `?until=2026-12-20T00:00:00Z` with the newest up to
that time (an offset is required).

A metering plug or another device that measures a single consumer sends its
counter to `/api/device/consumer-readings`, with the name of what it measures
at the moment. A new name makes a new consumer (at most 20 per PV system):

```sh
curl https://<host>/api/device/consumer-readings \
  -H "Authorization: Bearer msk_..." -H "Content-Type: application/json" \
  -d '{"name": "Arbeitsplatz", "readings": [
       {"read_at": "2026-12-20T10:15:00Z", "energy_kwh": 12.345}]}'
```

`read_at` may also be a Unix time in seconds. Each name belongs to one device:
the counters of two would look like endless resets. States are stored as they
come, and `consumers.py` decides what a falling or jumping counter means:

| Next state | Energy in between |
| --- | --- |
| higher | the difference |
| less than half | reset: counts from zero, what was used just before is lost |
| a bit lower | none: a power cut before the device saved its counter |
| more than 25 kW would explain | none: another device or consumer |

On days with many readings only the first one is shown and used for the
calibration.

## Location

The weather needs coordinates. `locations.py` takes the owner's own ones, or
the middle of the part of the postcode area that lies in the chosen
municipality (`data/postal_code_areas.csv`, see the README there for source
and license). Coordinates are only kept with two decimals (about 1 km), since
an exact position would be the owner's home address.

## Weather

`update_weather.py` loads hourly radiation, temperature and wind from
[Open-Meteo](https://open-meteo.com) for every location of a PV system; in
the cluster a CronJob runs it every three hours:

```sh
uv run --env-file .env python -m mein_sonnenstrom.api.update_weather
```

| `source` | Content | Range |
| --- | --- | --- |
| `forecast` | newest forecast (DWD ICON) | next days |
| `day_ahead` | what DWD ICON forecast a day ahead | since 2024, up to today |
| `satellite` | radiation from satellite images (CM SAF SARAH-3), air from ECMWF | up to 10 years |

The two historical series start with the first reading of a production meter
at the location; without readings only the forecast is loaded. Factors that
fit the metered energy to one source do not fit another, so never mix them.

- The satellite sees clouds shifted against the ground, so its radiation is
  taken 4 km north and 3 km west of the location, as the weighted mean of the
  four cells (0.05 degrees) around that point. Open-Meteo names these cells
  by their south-west corner, not by their centre (`satellite_cells` in
  `open_meteo.py`).
- License: CC BY 4.0, to be named where the data is shown. The free API is
  only for non-commercial use and limited to 10,000 calls per day.
- Privacy: Open-Meteo only gets the rounded coordinates. Locations without a
  PV system are deleted with their weather, and logs only contain their IDs.

## Expected energy

`pv_model.py` calculates the energy of a PV system from the weather,
`calibration.py` fits two parameters of it to the readings of the production
meter: a factor for all constant losses, and the elevation of the sun below
which obstacles keep off the direct light. Both are calculated on request
(less than a second for several years) and kept in memory only, as long
as nothing they depend on changes.

- The forecast uses parameters fitted to the `day_ahead` series, the
  comparison with past readings those fitted to `satellite`.
- Without enough readings typical values count, and the result is marked as
  an estimate (`is_calibrated`).
- `typical_error` is honest: each period is predicted by a fit without it.
- Periods far off (snow, outages, misread meters) have little influence on
  the fit and are marked as unusual.
- Periods with (almost) no metered energy although the weather allowed some
  count as an outage, e.g. a data logger without Wi-Fi. They and the short
  periods next to them, which it may have affected in part, are left out of
  the fit and of `typical_error`. An outage within a longer period cannot be
  recognized.

## MaStR

Users can look up their solar unit in the Marktstammdatenregister by its
number (`SEE...`) and take over the data. `mastr.py` asks the MaStR's [web
service](https://www.marktstammdatenregister.de/MaStRHilfe/subpages/webdienst.html)
(SOAP, `GetEinheitSolar`), `mastr_units.py` serves and stores the result.

- Access: a user of type "Webdienst-Benutzer" in the MaStR, with a key and
  the role "Lesender Vertreter" of a market actor.
- Privacy: for units of that market actor the key also sees non-public data
  (e.g. the address). Only the fields of `mastr.Unit` are passed on; check
  that a new field is public before adding it.
- Limits: the MaStR allows 100,000 requests per day. The API asks at most 30
  times per user and 1,000 times in total per hour and caches units for an
  hour.
- A rejected key stops all requests until the next start (log: "MaStR
  rejects the key"), since the MaStR blocks an IP address after ten wrong
  keys in a row.
- What users entered always counts: data from the MaStR is only a suggestion
  for the form and shown for comparison. It knows directions and tilts only
  roughly (eight directions, ranges such as 21 to 40 degrees).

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
- `GET /api/postal-codes/{postal_code}/municipalities`: municipalities in a
  postcode area, largest part first; empty if the postcode has no area
- `GET /api/me`: the logged-in user (`sub`, `username`, `email`, `name`);
  401 when not logged in
- `GET|POST /api/me/pv-systems`, `PUT|DELETE /api/me/pv-systems/{id}`: the
  user's PV systems with their arrays; somebody else's answer 404. `PUT`
  replaces the whole PV system: arrays missing in the list are deleted.
- `DELETE /api/me/pv-systems`: deletes all of them with everything that
  belongs to them, i.e. all data of the user. The login in Keycloak stays.
  A new table about a user must refer to `pv_system` or be deleted here, too.
- `GET|POST /api/me/pv-systems/{id}/meter-readings`,
  `DELETE /api/me/pv-systems/{id}/meter-readings/{reading_id}`: meter
  readings. `POST` takes a list and stores all or none (422 if a meter would
  run backwards or a time has two values); readings already stored are
  skipped, so a file can be imported again. Times without an offset are
  German local time.
- `GET /api/me/pv-systems/{id}/forecast`: radiation, temperature and
  expected energy of the next days
- `GET /api/me/pv-systems/{id}/comparison`: metered and computed energy
  between the readings of the production meter
- `GET /api/me/pv-systems/{id}/day-curve?day=2026-12-20`: metered energy per
  hour of a day with many readings (from a device), computed with the
  weather that came and with the forecast of the day before; also what was
  fed in, taken from the grid and went through the battery, if these meters
  have readings that day, and the energy of single consumers
  (`consumers_kwh`, by their ID; before the first and after the last reading
  of a consumer only the measured part of an hour or day counts);
  without `day` the newest such day, else the nearest one to `day`; with the
  oldest and the newest such day
- `GET /api/me/pv-systems/{id}/month-curve?month=2026-12`: the same per day
  of a month, and all months with such days; the newest day may count until
  the last full hour only that all its meters have (`until`)
- `GET /api/me/pv-systems/{id}/year-curve?year=2026`: the same for all days of
  a year, which the page sums up per month
- All three curves also tell where the energy of each consumer came from
  (`consumers_sources`: roof, battery, grid). That is not measured: a consumer
  is taken to have the same mix as the whole household in each hour.
- `GET|POST /api/me/pv-systems/{id}/device-keys`,
  `DELETE /api/me/pv-systems/{id}/device-keys/{key_id}`: names of the keys
  and when they were created and last used; only `POST` answers with the key
- `GET /api/me/pv-systems/{id}/electricity-prices`,
  `PUT|DELETE /api/me/pv-systems/{id}/electricity-prices/{valid_from}`: what
  electricity from the grid costs from a day on (ct per kWh, and the base
  price in euros per year), until the next price starts. The curves tell the
  price of each hour or day, and the page calculates the costs.
- `GET /api/me/pv-systems/{id}/feed-in-tariffs`,
  `PUT|DELETE /api/me/pv-systems/{id}/feed-in-tariffs/{valid_from}`: the same
  for what is paid per kWh fed in, and optionally per kWh produced but used in
  the house (PV systems commissioned from 2009 to March 2012)
- `GET /api/me/pv-systems/{id}/consumers`,
  `DELETE /api/me/pv-systems/{id}/consumers/{consumer_id}`: single consumers
  with their last reading and their energy on that day; `DELETE` also deletes
  the readings
- `GET /api/login-deletion`: redirects to Keycloak, where users delete their
  login (`login_deletion.py`). The realm needs the action `delete_account`,
  the role `delete-account` of the client `account` for its users, and
  `<origin>/meine-anlage` as a redirect URI of the client.
- `GET /api/me/export`: everything stored about the user as a ZIP, see
  `export.py`: JSON with all data and a CSV file per meter, which the page
  can import again. New columns about a user belong in there, too.
- `POST /api/device/meter-readings`: readings sent by a device
- `POST /api/device/consumer-readings`: the same for a single consumer
- `GET /api/device/meter-readings/last?until=...`: newest reading per meter
- `GET /api/me/mastr-units/{number}`: public data of a solar unit in the
  MaStR; 404 if there is none, 429 after too many lookups, 503 if the MaStR
  does not answer

## Checks

```sh
uv run ruff format && uv run ruff check && uv run ty check
```

## Tests

```sh
uv run --env-file .env.example pytest
```

`tests/` sends requests to the whole app with a real Postgres; only Keycloak
is replaced, by a signing key of the tests. They need the database server
from the setup above and create a database of their own there for each run.
For another server set `MEIN_SONNENSTROM_API_DATABASE_URL`; its user must be
allowed to create databases.

`test_access.py` checks that nobody gets at somebody else's PV system. It
takes the endpoints from the app, so new ones are covered at once: they fail
until they check the owner (`get_system`) and, if they need a body, have one
in `BODIES`. New endpoints outside `/api/me` must be listed in
`WITHOUT_LOGIN`.
