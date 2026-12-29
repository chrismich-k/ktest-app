"""Client for the weather data of Open-Meteo (https://open-meteo.com).

Free for non-commercial use without a key, CC BY 4.0, less than 10,000 calls
per day, 5,000 per hour and 600 per minute. Long time ranges count as
several calls (`cost`).
"""

import http.client
import json
import math
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from enum import StrEnum

# Ranges nobody asked for lately can take Open-Meteo minutes. It goes on
# working on a request given up here and then rejects others ("too many
# concurrent requests"), so better wait long than ask again.
TIMEOUT_SECONDS = 300
ATTEMPTS = 4
PAUSE_SECONDS = 60
CALLS_PER_MINUTE = 200

RADIATION = (
    "shortwave_radiation",
    "direct_normal_irradiance",
    "diffuse_radiation",
)
AIR = ("temperature_2m", "wind_speed_10m")
# degrees, cells of the satellite data
SATELLITE_GRID = 0.05
# The satellite looks from the south, so it sees clouds too far north; and
# its images lie a bit to the west, for unknown reasons. Fitted to stations
# of the DWD all over Germany, 2023 to 2026: the error of the hours falls by
# 8 %, together with the mean of four cells.
SATELLITE_NORTH_KM, SATELLITE_WEST_KM = 4, 3
KM_PER_DEGREE = 111.2


class Source(StrEnum):
    """Factors that fit one source do not fit another: never mix them."""

    # newest forecast for the next days (DWD ICON)
    FORECAST = "forecast"
    # what DWD ICON forecast a day ahead
    DAY_AHEAD = "day_ahead"
    # radiation seen by satellite (CM SAF SARAH-3), air from ECMWF's analysis
    SATELLITE = "satellite"


class OpenMeteoError(Exception):
    """No usable answer."""


class LimitReached(OpenMeteoError):
    """Too many calls: stop asking for now."""


@dataclass(frozen=True)
class Hour:
    """Mean radiation (W/m2) of the hour that ends at `ends_at`, and the air
    at that time (degrees Celsius, m/s)."""

    ends_at: datetime
    global_horizontal: float
    direct_normal: float
    diffuse_horizontal: float
    temperature: float
    wind_speed: float


def _request_cost(first: date, last: date) -> float:
    """Calls a request for up to ten variables counts as."""
    return max(1.0, ((last - first).days + 1) / 14)


def cost(source: Source, first: date, last: date) -> float:
    """Calls `fetch` counts as, at most."""
    # radiation of four cells, and the air
    requests = 5 if source == Source.SATELLITE else 1
    return requests * _request_cost(first, last)


def _rejected(error: urllib.error.HTTPError) -> OpenMeteoError:
    try:
        reason = str(json.load(error)["reason"])
    except (OSError, ValueError, KeyError, TypeError):
        reason = ""
    message = f"HTTP status {error.code} {reason}".strip()
    if error.code == 429 and ("Hourly" in reason or "Daily" in reason):
        return LimitReached(message)
    return OpenMeteoError(message)


def _get(url: str) -> dict:
    attempt = 1
    while True:
        try:
            with urllib.request.urlopen(
                url, timeout=TIMEOUT_SECONDS
            ) as response:
                return json.load(response)
        except urllib.error.HTTPError as e:
            error = _rejected(e)
            # 429 also means per minute, or too many at the same time
            if isinstance(error, LimitReached) or (
                e.code < 500 and e.code != 429
            ):
                raise error from e
        except TimeoutError as e:
            raise OpenMeteoError("timeout") from e
        except (OSError, http.client.HTTPException, ValueError) as e:
            error = OpenMeteoError(type(e).__name__)
        if attempt == ATTEMPTS:
            raise error
        attempt += 1
        time.sleep(PAUSE_SECONDS)


def _hourly(
    host: str,
    path: str,
    latitude: float,
    longitude: float,
    first: date,
    last: date,
    variables: tuple[str, ...],
    model: str | None,
    cell_selection: str | None = None,
) -> dict[datetime, list[float | None]]:
    query = {
        "latitude": latitude,
        "longitude": longitude,
        "start_date": first.isoformat(),
        "end_date": last.isoformat(),
        "hourly": ",".join(variables),
        "timezone": "UTC",
        "wind_speed_unit": "ms",
    }
    if model:
        query["models"] = model
    if cell_selection:
        query["cell_selection"] = cell_selection
    answer = _get(
        f"https://{host}.open-meteo.com/v1/{path}"
        f"?{urllib.parse.urlencode(query)}"
    )
    # so that a long history does not use up the limit per minute
    time.sleep(_request_cost(first, last) * 60 / CALLS_PER_MINUTE)
    try:
        hourly = answer["hourly"]
        columns = [hourly[name] for name in variables]
        times = [
            datetime.fromisoformat(text).replace(tzinfo=UTC)
            for text in hourly["time"]
        ]
        rows = zip(*columns, strict=True)
        return dict(zip(times, map(list, rows), strict=True))
    except (KeyError, TypeError, ValueError) as e:
        raise OpenMeteoError("unexpected answer") from e


def satellite_cells(
    latitude: float, longitude: float
) -> list[tuple[float, float, float]]:
    """The satellite's cells around the place whose radiation it shows for
    this one: what to ask for (latitude, longitude), and the weight.

    Open-Meteo takes the south-west corner of these cells for their centre,
    so this is what to ask for; the weights count from the true centres."""
    east = -SATELLITE_WEST_KM / math.cos(math.radians(latitude))

    def neighbours(degrees: float) -> list[tuple[float, float]]:
        cells = degrees / SATELLITE_GRID - 0.5
        low = math.floor(cells)
        return [
            (round(low * SATELLITE_GRID, 2), 1 - (cells - low)),
            (round((low + 1) * SATELLITE_GRID, 2), cells - low),
        ]

    return [
        (south, west, a * b)
        for south, a in neighbours(
            latitude + SATELLITE_NORTH_KM / KM_PER_DEGREE
        )
        for west, b in neighbours(longitude + east / KM_PER_DEGREE)
    ]


def _satellite_radiation(
    latitude: float, longitude: float, first: date, last: date
) -> dict[datetime, list[float | None]]:
    """Weighted mean of the cells, for hours all of them have."""
    total: dict[datetime, list[float]] | None = None
    for south, west, weight in satellite_cells(latitude, longitude):
        # Without the model this host silently answers with ECMWF's
        # analysis instead of satellite data.
        cell = _hourly(
            "satellite-api",
            "archive",
            south,
            west,
            first,
            last,
            RADIATION,
            "eumetsat_sarah3",
            # the default may prefer a neighbour of similar height
            "nearest",
        )
        parts = {
            at: [weight * value for value in values if value is not None]
            for at, values in cell.items()
        }
        if total is None:
            total = parts
        else:
            total = {
                at: [a + b for a, b in zip(total[at], part, strict=True)]
                for at, part in parts.items()
                if at in total and len(part) == len(total[at])
            }
    return {
        at: [*values]
        for at, values in (total or {}).items()
        if len(values) == len(RADIATION)
    }


def _complete(rows: dict[datetime, list[float | None]]) -> Iterator[Hour]:
    for ends_at, values in rows.items():
        numbers = [value for value in values if value is not None]
        if len(numbers) == len(RADIATION + AIR):
            yield Hour(ends_at, *numbers)


def fetch(
    source: Source, latitude: float, longitude: float, first: date, last: date
) -> list[Hour]:
    """Hours of these days (UTC), without those that lack a value."""
    place = (latitude, longitude, first, last)
    match source:
        case Source.FORECAST:
            rows = _hourly(
                "api", "forecast", *place, RADIATION + AIR, "icon_seamless"
            )
        case Source.DAY_AHEAD:
            variables = tuple(f"{v}_previous_day1" for v in RADIATION + AIR)
            rows = _hourly(
                "previous-runs-api",
                "forecast",
                *place,
                variables,
                "icon_seamless",
            )
        case Source.SATELLITE:
            radiation = _satellite_radiation(*place)
            air = _hourly("archive-api", "archive", *place, AIR, None)
            rows = {
                at: values + air[at]
                for at, values in radiation.items()
                if at in air
            }
    return list(_complete(rows))


def today() -> date:
    return datetime.now(UTC).date()


@dataclass(frozen=True)
class History:
    # first day with data
    first_day: date
    # until a day is complete
    delay: timedelta
    # per request; longer ones take too long
    max_days: int


HISTORY = {
    # what was forecast a day ahead exists for the whole of today already
    # (it comes from yesterday's runs), so today's metered hours can be
    # compared with it while the day goes on
    Source.DAY_AHEAD: History(date(2024, 1, 19), timedelta(days=0), 90),
    Source.SATELLITE: History(date(1983, 1, 1), timedelta(days=3), 365),
}
FORECAST_DAYS = 7
