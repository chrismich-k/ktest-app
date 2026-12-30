"""Outages must not distort the fit."""

from dataclasses import replace

import numpy as np
import pytest

from mein_sonnenstrom.api.calibration import (
    DAY,
    Calibration,
    Period,
    calibrate,
    modules_of,
)
from mein_sonnenstrom.api.models import PvArray, PvSystem, WeatherLocation
from mein_sonnenstrom.api.pv_model import (
    Parameters,
    Weather,
    potential,
    power,
    sun_position,
)

START = 1_746_050_400  # 2025-05-01 00:00 in Germany
DAYS = 120
PLACE = WeatherLocation(latitude=51.0, longitude=10.0)
SYSTEM = PvSystem(
    arrays=[PvArray(peak_power_kwp=5.0, tilt_deg=30, azimuth_deg=180)]
)
TRUE = Parameters(factor=0.85, shading_deg=8.0)


def make_weather() -> Weather:
    ends_at = START + 3600.0 * np.arange(1, 24 * DAYS + 1)
    elevation, _, _ = sun_position(ends_at - 1800, 51.0, 10.0)
    height = np.clip(np.sin(elevation), 0, None)
    # sunny and cloudy days
    clear = np.repeat(np.random.default_rng(1).uniform(0, 1, DAYS), 24)
    direct = np.where(height > 0, 800 * clear, 0)
    diffuse = 250 * height
    return Weather(
        ends_at,
        direct * height + diffuse,
        direct,
        diffuse,
        np.full_like(ends_at, 15.0),
        np.full_like(ends_at, 3.0),
    )


WEATHER = make_weather()


def make_periods() -> list[Period]:
    hours = potential(WEATHER, modules_of(SYSTEM), 51.0, 10.0)
    daily = power(hours, TRUE, None).reshape(DAYS, 24).sum(axis=1)
    return [
        Period(START + DAY * i, START + DAY * (i + 1), float(kwh))
        for i, kwh in enumerate(daily)
    ]


def fit(periods: list[Period]) -> Calibration:
    return calibrate(WEATHER, SYSTEM, PLACE, periods)


def test_outage_is_left_out():
    periods = make_periods()
    undisturbed = fit(periods)
    assert not any(p.is_outage for p in undisturbed.periods)
    assert undisturbed.parameters.factor == pytest.approx(0.85, abs=0.02)

    # off for 40 days, and for a part of the days before and after
    for i in range(50, 90):
        periods[i] = replace(periods[i], metered_kwh=0.0)
    for i in (49, 90):
        periods[i] = replace(
            periods[i], metered_kwh=periods[i].metered_kwh / 5
        )
    result = fit(periods)
    assert [i for i, p in enumerate(result.periods) if p.is_outage] == list(
        range(50, 90)
    )
    # still shows what would have been possible
    assert all(p.computed_kwh for p in result.periods)
    assert result.parameters.factor == pytest.approx(
        undisturbed.parameters.factor, abs=0.01
    )
    assert result.parameters.shading_deg == pytest.approx(
        undisturbed.parameters.shading_deg, abs=1
    )
    assert result.typical_error is not None
    assert result.typical_error < 0.03


def test_nothing_but_outages():
    result = fit([replace(p, metered_kwh=0.0) for p in make_periods()])
    assert not result.is_calibrated
    assert result.typical_error is None
    assert all(p.is_outage for p in result.periods)
