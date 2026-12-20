"""What a PV system yields in given weather.

The usual chain of simple models: position of the sun, radiation on the
tilted modules (Hay-Davies), losses by reflection (ASHRAE), warm modules
(Faiman), limit of the inverters. What it cannot know (cables, dirt, aging,
trees) is in two parameters that calibration.py fits to meter readings.
"""

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

type Array = np.ndarray

SOLAR_CONSTANT = 1361.0  # W/m2
ALBEDO = 0.25
REFLECTION = 0.05  # ASHRAE b0
DIFFUSE_TRANSMISSION = 0.95
# power per degree the cells are warmer than 25 degrees Celsius
TEMPERATURE_COEFFICIENT = -0.004
# how gradually shading sets in, degrees of the sun's elevation
SHADING_WIDTH = 2.0

# if the owner has not entered them
DEFAULT_TILT = 30.0
DEFAULT_AZIMUTH = 180.0


@dataclass(frozen=True)
class Weather:
    """Columns as in open_meteo.Hour; `ends_at` in seconds since 1970."""

    ends_at: Array
    global_horizontal: Array
    direct_normal: Array
    diffuse_horizontal: Array
    temperature: Array
    wind_speed: Array


@dataclass(frozen=True)
class Modules:
    peak_power_kwp: float
    tilt_deg: float | None
    azimuth_deg: float | None


@dataclass(frozen=True)
class Parameters:
    # share of the rated power that arrives at the meter
    factor: float
    # elevation of the sun (degrees) at which obstacles let half of the
    # direct light through
    shading_deg: float


@dataclass(frozen=True)
class Potential:
    """Power (kW) per hour before losses and shading."""

    direct: Array
    diffuse: Array
    elevation_deg: Array


def sun_position(time: Array, latitude: float, longitude: float):
    """Elevation and azimuth (radians, from north) and its distance (AU).
    Low precision formulas of the Astronomical Almanac: within 0.01 degrees,
    without refraction."""
    days = time / 86400 - 10957.5  # since 2000-01-01 12:00
    anomaly = np.radians(357.528 + 0.9856003 * days)
    longitude_ecliptic = np.radians(
        280.460
        + 0.9856474 * days
        + 1.915 * np.sin(anomaly)
        + 0.020 * np.sin(2 * anomaly)
    )
    obliquity = np.radians(23.439 - 0.0000004 * days)
    right_ascension = np.arctan2(
        np.cos(obliquity) * np.sin(longitude_ecliptic),
        np.cos(longitude_ecliptic),
    )
    declination = np.arcsin(np.sin(obliquity) * np.sin(longitude_ecliptic))
    sidereal_time = np.radians(280.46062 + 360.98564737 * days + longitude)
    hour_angle = sidereal_time - right_ascension
    phi = np.radians(latitude)
    elevation = np.arcsin(
        np.sin(phi) * np.sin(declination)
        + np.cos(phi) * np.cos(declination) * np.cos(hour_angle)
    )
    azimuth = np.arctan2(
        -np.sin(hour_angle),
        np.tan(declination) * np.cos(phi) - np.sin(phi) * np.cos(hour_angle),
    )
    distance = (
        1.00014 - 0.01671 * np.cos(anomaly) - 0.00014 * np.cos(2 * anomaly)
    )
    return elevation, azimuth, distance


def potential(
    weather: Weather,
    modules: Sequence[Modules],
    latitude: float,
    longitude: float,
) -> Potential:
    # radiation is the mean of the hour: take the sun in its middle
    elevation, azimuth, distance = sun_position(
        weather.ends_at - 1800, latitude, longitude
    )
    # share of the diffuse light that comes from around the sun
    circumsolar = np.clip(
        weather.direct_normal * distance**2 / SOLAR_CONSTANT, 0, 1
    )
    direct = np.zeros_like(elevation)
    diffuse = np.zeros_like(elevation)
    for area in modules:
        tilt = np.radians(
            DEFAULT_TILT if area.tilt_deg is None else area.tilt_deg
        )
        facing = np.radians(
            DEFAULT_AZIMUTH if area.azimuth_deg is None else area.azimuth_deg
        )
        # cosine of the angle between sun and modules, 0 behind them
        incidence = np.clip(
            np.sin(elevation) * np.cos(tilt)
            + np.cos(elevation) * np.sin(tilt) * np.cos(azimuth - facing),
            0,
            1,
        )
        beam = weather.direct_normal * incidence
        sky = weather.diffuse_horizontal * (
            circumsolar * incidence / np.maximum(np.sin(elevation), 0.01745)
            + (1 - circumsolar) * (1 + np.cos(tilt)) / 2
        )
        ground = weather.global_horizontal * ALBEDO * (1 - np.cos(tilt)) / 2
        transmission = np.clip(
            1 - REFLECTION * (1 / np.maximum(incidence, 0.01) - 1), 0, 1
        )
        cell = weather.temperature + (beam + sky + ground) / (
            25 + 6.84 * weather.wind_speed
        )
        kw_per_radiation = (
            area.peak_power_kwp
            / 1000
            * (1 + TEMPERATURE_COEFFICIENT * (cell - 25))
        )
        direct += kw_per_radiation * beam * transmission
        diffuse += kw_per_radiation * (sky + ground) * DIFFUSE_TRANSMISSION
    return Potential(direct, diffuse, np.degrees(elevation))


def unshaded(elevation_deg: Array, shading_deg: float) -> Array:
    return 1 / (1 + np.exp((shading_deg - elevation_deg) / SHADING_WIDTH))


def power(
    hours: Potential, parameters: Parameters, limit_kw: float | None
) -> Array:
    """Mean power (kW) per hour, which is also its energy (kWh)."""
    light = unshaded(hours.elevation_deg, parameters.shading_deg)
    kw = parameters.factor * (hours.direct * light + hours.diffuse)
    return kw if limit_kw is None else np.minimum(kw, limit_kw)
