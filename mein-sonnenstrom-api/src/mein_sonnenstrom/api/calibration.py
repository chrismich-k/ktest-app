"""Fits the PV model to the readings of the production meter.

Per weather source, as their radiation differs systematically. Few or poor
readings move the parameters only a little away from typical values.
"""

import threading
from collections import OrderedDict
from collections.abc import Callable, Hashable
from dataclasses import dataclass
from itertools import pairwise

import numpy as np
from sqlalchemy import BigInteger, cast, extract, func, select
from sqlalchemy.orm import Session

from mein_sonnenstrom.api.meter_readings import thinned
from mein_sonnenstrom.api.models import (
    Meter,
    MeterReading,
    PvSystem,
    WeatherHour,
    WeatherLocation,
    WeatherSeries,
)
from mein_sonnenstrom.api.open_meteo import Source
from mein_sonnenstrom.api.pv_model import (
    Array,
    Modules,
    Parameters,
    Weather,
    potential,
    power,
    unshaded,
)

# typical values and how far PV systems usually are from them
TYPICAL = Parameters(factor=0.75, shading_deg=3.0)
FACTOR_SPREAD = 0.1
SHADING_SPREAD = 6.0

FACTORS = np.linspace(0.3, 1.2, 181)
SHADINGS = np.arange(0.0, 31.0)
# energies are computed for these factors only; in between they are linear
COARSE_FACTORS = np.linspace(0.3, 1.2, 13)

DAY = 86400
# shorter periods are joined: the model is meant for days, not for hours
MIN_PERIOD = DAY
MAX_PERIODS = 1000
# hours a period may lack
MAX_MISSING = 0.01
# with less metered time the result counts as an estimate
MIN_CALIBRATED = 30 * DAY
# periods that say something about the error of a forecast
SHORT_PERIOD = 35 * DAY
MIN_SHORT_PERIODS = 5
# less than this share of the typical energy: the PV system or its meter was
# off, offline or under snow
OUTAGE_SHARE = 0.01
# an outage rarely starts and ends with a reading: the periods next to it are
# not used for the fit either, unless they are longer than this
MAX_BESIDE_OUTAGE = 7 * DAY


@dataclass(frozen=True)
class Period:
    """Time between two meter readings, seconds since 1970."""

    start: float
    end: float
    metered_kwh: float
    # None without (complete) weather data
    computed_kwh: float | None = None
    # far more off than usual
    is_unusual: bool = False
    # (almost) nothing was metered, not used for the fit
    is_outage: bool = False


@dataclass(frozen=True)
class Calibration:
    parameters: Parameters
    is_calibrated: bool
    # mean error of short periods, each predicted without using it for the
    # fit, relative to the metered energy
    typical_error: float | None
    periods: list[Period]


def weather_location(
    session: Session, system: PvSystem
) -> WeatherLocation | None:
    """None if no weather is loaded yet (update_weather.py)."""
    location = system.location
    if location is None:
        return None
    return session.scalar(
        select(WeatherLocation).where(
            WeatherLocation.latitude == location.latitude,
            WeatherLocation.longitude == location.longitude,
        )
    )


def load_weather(
    session: Session, place: WeatherLocation, source: Source
) -> Weather:
    rows = session.execute(
        select(
            cast(extract("epoch", WeatherHour.ends_at), BigInteger),
            WeatherHour.global_horizontal,
            WeatherHour.direct_normal,
            WeatherHour.diffuse_horizontal,
            WeatherHour.temperature,
            WeatherHour.wind_speed,
        )
        .where(
            WeatherHour.location_id == place.id, WeatherHour.source == source
        )
        .order_by(WeatherHour.ends_at)
    ).all()
    columns = np.array(rows, dtype=float).reshape(-1, 6).T
    return Weather(*columns)


def modules_of(system: PvSystem) -> list[Modules]:
    return [
        Modules(a.peak_power_kwp, a.tilt_deg, a.azimuth_deg)
        for a in system.arrays
    ]


def load_periods(session: Session, system: PvSystem) -> list[Period]:
    states = [
        (reading.read_at.timestamp(), reading.energy_kwh)
        for reading in session.scalars(
            thinned(system.id).where(MeterReading.meter == Meter.PRODUCTION)
        )
    ]
    if len(states) < 2:
        return []
    shortest = MIN_PERIOD
    while True:
        kept = [states[0]]
        for state in states[1:]:
            if state[0] - kept[-1][0] >= shortest:
                kept.append(state)
        if len(kept) <= MAX_PERIODS + 1:
            break
        shortest *= 2
    return [
        Period(start, end, energy - before)
        for (start, before), (end, energy) in pairwise(kept)
    ]


class _Sums:
    """Sums of hourly values over periods; cut hours count in proportion."""

    def __init__(self, ends_at: Array, periods: list[Period]):
        self.starts = np.array([p.start for p in periods])
        self.ends = np.array([p.end for p in periods])
        # one step per hour without gaps: a missing hour adds nothing
        first = ends_at[0] - 3600
        self.slots = np.round((ends_at - first) / 3600).astype(int)
        self.times = first + 3600 * np.arange(self.slots[-1] + 1)
        present = self(np.ones_like(ends_at))
        self.complete = (
            (self.starts >= first)
            & (self.ends <= ends_at[-1])
            & (present >= (1 - MAX_MISSING) * (self.ends - self.starts) / 3600)
        )

    def __call__(self, values: Array) -> Array:
        steps = np.zeros(len(self.times))
        steps[self.slots] = values
        total = np.cumsum(steps)
        return np.interp(self.ends, self.times, total) - np.interp(
            self.starts, self.times, total
        )


def calibrate(
    weather: Weather,
    system: PvSystem,
    place: WeatherLocation,
    periods: list[Period],
) -> Calibration:
    nothing = Calibration(TYPICAL, False, None, periods)
    if not periods or not system.arrays or len(weather.ends_at) == 0:
        return nothing
    sums = _Sums(weather.ends_at, periods)
    if not sums.complete.any():
        return nothing

    hours = potential(
        weather, modules_of(system), place.latitude, place.longitude
    )
    limit = system.inverter_power_kw
    all_metered = np.array([p.metered_kwh for p in periods])
    outage = sums.complete & (
        all_metered < OUTAGE_SHARE * sums(power(hours, TYPICAL, limit))
    )
    beside = np.zeros_like(outage)
    beside[1:] |= outage[:-1]
    beside[:-1] |= outage[1:]
    beside &= sums.ends - sums.starts <= MAX_BESIDE_OUTAGE
    used = np.flatnonzero(sums.complete & ~outage & ~beside)
    metered = all_metered[used]
    # seen with real readings: about 10 % for a week, 4 % for a month
    all_spread = np.sqrt(0.6 * (all_metered + 10) + (0.01 * all_metered) ** 2)
    spread = all_spread[used]

    # loss per shading, factor and period
    losses = np.empty((len(SHADINGS), len(FACTORS), len(used)))
    for i, shading in enumerate(SHADINGS):
        kw = (
            hours.direct * unshaded(hours.elevation_deg, shading)
            + hours.diffuse
        )
        coarse = np.array(
            [
                sums(np.minimum(f * kw, np.inf if limit is None else limit))[
                    used
                ]
                for f in COARSE_FACTORS
            ]
        )
        for j in range(len(used)):
            computed = np.interp(FACTORS, COARSE_FACTORS, coarse[:, j])
            off = (computed - metered[j]) / spread[j]
            # grows linearly for large errors: snow, outages and misread
            # meters must not dominate
            losses[i, :, j] = 2 * (np.sqrt(1 + off**2) - 1)
    prior = ((FACTORS - TYPICAL.factor) / FACTOR_SPREAD) ** 2 + (
        (SHADINGS[:, None] - TYPICAL.shading_deg) / SHADING_SPREAD
    ) ** 2
    total = prior + losses.sum(axis=2)

    def best(loss: Array) -> Parameters:
        i, k = np.unravel_index(np.argmin(loss), loss.shape)
        return Parameters(float(FACTORS[k]), float(SHADINGS[i]))

    parameters = best(total)
    all_computed = sums(power(hours, parameters, limit))

    short = np.flatnonzero((sums.ends - sums.starts)[used] <= SHORT_PERIOD)
    typical_error = None
    if len(short) >= MIN_SHORT_PERIODS and metered[short].sum() > 0:
        # many periods share the same parameters without them
        predicted: dict[Parameters, Array] = {}
        error = 0.0
        for j in short:
            without = best(total - losses[:, :, j])
            if without not in predicted:
                predicted[without] = sums(power(hours, without, limit))[used]
            error += abs(predicted[without][j] - metered[j])
        typical_error = float(error / metered[short].sum())

    result = list(periods)
    for index in np.flatnonzero(sums.complete):
        period = periods[index]
        off_by = abs(all_computed[index] - period.metered_kwh)
        result[index] = Period(
            period.start,
            period.end,
            period.metered_kwh,
            float(all_computed[index]),
            bool(off_by > 3 * all_spread[index]) and not outage[index],
            bool(outage[index]),
        )
    return Calibration(
        parameters,
        float((sums.ends - sums.starts)[used].sum()) >= MIN_CALIBRATED,
        typical_error,
        result,
    )


class _Cache[T]:
    """The newest results, shared by the requests of one process. Keys hold
    everything a result depends on, so nothing needs to be invalidated."""

    def __init__(self, size: int):
        self.size = size
        self.items: OrderedDict[Hashable, T] = OrderedDict()
        self.lock = threading.Lock()

    def get(self, key: Hashable, make: Callable[[], T]) -> T:
        with self.lock:
            if key in self.items:
                self.items.move_to_end(key)
                return self.items[key]
        value = make()
        with self.lock:
            self.items[key] = value
            while len(self.items) > self.size:
                self.items.popitem(last=False)
        return value


# about 4 MB for ten years of hours
_weather = _Cache[Weather](16)
_calibrations = _Cache[Calibration](256)


def cached_weather(
    session: Session, place: WeatherLocation, source: Source
) -> Weather:
    if source == Source.FORECAST:
        version = place.forecast_updated_at
    else:
        # update_weather.py changes it with the hours
        series = session.get(WeatherSeries, (place.id, source))
        version = series and (series.first_day, series.last_day)
    return _weather.get(
        (place.id, source, version),
        lambda: load_weather(session, place, source),
    )


def cached_calibration(
    session: Session, system: PvSystem, place: WeatherLocation, source: Source
) -> tuple[Calibration, Weather]:
    """Calibrated with the weather of `source`, and that weather."""
    weather = cached_weather(session, place, source)
    readings = session.execute(
        select(
            func.count(),
            func.max(MeterReading.read_at),
            func.sum(MeterReading.energy_kwh),
        ).where(
            MeterReading.pv_system_id == system.id,
            MeterReading.meter == Meter.PRODUCTION,
        )
    ).one()
    key = (
        system.id,
        source,
        place.id,
        len(weather.ends_at),
        weather.ends_at[-1] if len(weather.ends_at) else None,
        tuple(modules_of(system)),
        system.inverter_power_kw,
        tuple(readings),
    )
    calibration = _calibrations.get(
        key,
        lambda: calibrate(
            weather, system, place, load_periods(session, system)
        ),
    )
    return calibration, weather
