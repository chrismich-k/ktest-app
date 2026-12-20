"""Loads the weather at the locations of all PV systems.

Runs every few hours as a CronJob:
    python -m mein_sonnenstrom.api.update_weather

Every location gets the forecast. Those with readings of the production
meter also get the history since the first one, to compare the weather with
the metered energy. What is missing after a failure or because of the limits
follows in the next run.
"""

import logging
import sys
from collections.abc import Iterable
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from mein_sonnenstrom.api import open_meteo
from mein_sonnenstrom.api.db import engine
from mein_sonnenstrom.api.models import (
    Meter,
    MeterReading,
    PvSystem,
    WeatherHour,
    WeatherLocation,
    WeatherSeries,
)
from mein_sonnenstrom.api.open_meteo import (
    FORECAST_DAYS,
    HISTORY,
    Hour,
    LimitReached,
    OpenMeteoError,
    Source,
    cost,
    fetch,
)

log = logging.getLogger(__name__)

# calls for history per run: with eight runs a day well below the limit
MAX_HISTORY_COST = 800
MAX_HISTORY = timedelta(days=10 * 365)
# older forecasts are replaced by the day-ahead series
KEEP_FORECAST = timedelta(days=3)
# a day still incomplete after this time stays so
GIVE_UP = timedelta(days=14)


class _BudgetUsedUp(Exception):
    pass


class _Budget:
    def __init__(self, calls: float):
        self.calls = calls

    def spend(self, calls: float) -> None:
        if calls > self.calls:
            raise _BudgetUsedUp
        self.calls -= calls


def sync_locations(session: Session) -> dict[int, date | None]:
    """Creates and deletes locations to match the PV systems. Returns the
    day of the first production reading by location ID."""
    first_readings = {
        system_id: read_at
        for system_id, read_at in session.execute(
            select(MeterReading.pv_system_id, func.min(MeterReading.read_at))
            .where(MeterReading.meter == Meter.PRODUCTION)
            .group_by(MeterReading.pv_system_id)
        )
    }
    needed: dict[tuple[float, float], date | None] = {}
    for system in session.scalars(select(PvSystem)):
        place = system.location
        if place is None:
            continue
        key = (place.latitude, place.longitude)
        days = [needed.get(key)]
        if system.id in first_readings:
            days.append(first_readings[system.id].astimezone(UTC).date())
        needed[key] = min((d for d in days if d is not None), default=None)

    known = {
        (place.latitude, place.longitude): place
        for place in session.scalars(select(WeatherLocation))
    }
    for key, place in known.items():
        # where somebody's PV system used to be is nobody's business
        if key not in needed:
            session.delete(place)
    for latitude, longitude in needed.keys() - known.keys():
        place = WeatherLocation(latitude=latitude, longitude=longitude)
        session.add(place)
        known[latitude, longitude] = place
    session.commit()
    return {known[key].id: day for key, day in needed.items()}


def store(
    session: Session, location_id: int, source: Source, hours: Iterable[Hour]
) -> None:
    rows = [
        {"location_id": location_id, "source": source, **vars(hour)}
        for hour in hours
    ]
    if not rows:
        return
    statement = insert(WeatherHour)
    key = ("location_id", "source", "ends_at")
    session.execute(
        statement.on_conflict_do_update(
            index_elements=key,
            set_={
                name: statement.excluded[name]
                for name in rows[0]
                if name not in key
            },
        ),
        rows,
    )


def update_forecast(session: Session, place: WeatherLocation) -> None:
    today = open_meteo.today()
    hours = fetch(
        Source.FORECAST,
        place.latitude,
        place.longitude,
        # the day starts earlier in Germany than in UTC
        today - timedelta(days=1),
        today + timedelta(days=FORECAST_DAYS - 1),
    )
    if not hours:
        raise OpenMeteoError("forecast without values")
    store(session, place.id, Source.FORECAST, hours)
    session.execute(
        delete(WeatherHour).where(
            WeatherHour.location_id == place.id,
            WeatherHour.source == Source.FORECAST,
            WeatherHour.ends_at < datetime.now(UTC) - KEEP_FORECAST,
        )
    )
    place.forecast_updated_at = datetime.now(UTC)
    session.commit()


def _last_complete_day(hours: list[Hour]) -> date | None:
    counts: dict[date, int] = {}
    for hour in hours:
        day = hour.ends_at.date()
        counts[day] = counts.get(day, 0) + 1
    return max((d for d, count in counts.items() if count == 24), default=None)


def update_history(
    session: Session,
    place: WeatherLocation,
    source: Source,
    since: date,
    budget: _Budget,
) -> None:
    """Extends the stored days [first_day, last_day] to [since, newest] in
    several requests. Every step leaves a range without gaps."""
    history = HISTORY[source]
    newest = open_meteo.today() - history.delay
    since = max(since, history.first_day, newest - MAX_HISTORY)
    step = timedelta(days=history.max_days - 1)
    series = session.get(WeatherSeries, (place.id, source))

    def load(first: date, last: date) -> list[Hour]:
        budget.spend(cost(first, last) * (2 if source == "satellite" else 1))
        hours = fetch(source, place.latitude, place.longitude, first, last)
        store(session, place.id, source, hours)
        return hours

    while True:
        first = series.last_day + timedelta(days=1) if series else since
        if first > newest:
            break
        last = min(first + step, newest)
        covered = _last_complete_day(load(first, last))
        if last < open_meteo.today() - GIVE_UP:
            covered = last
        if covered is None:
            # not there yet, or an outage: asks again in the next run
            session.rollback()
            break
        if series is None:
            series = WeatherSeries(
                location_id=place.id, source=source, first_day=first
            )
            session.add(series)
        series.last_day = covered
        session.commit()
        if covered < last:
            break

    # somebody has entered older readings
    while series and series.first_day > since:
        last = series.first_day - timedelta(days=1)
        first = max(last - step, since)
        load(first, last)
        series.first_day = first
        session.commit()


def update_weather(session: Session) -> bool:
    """False if something failed."""
    first_readings = sync_locations(session)
    places = [session.get_one(WeatherLocation, i) for i in first_readings]
    failed = 0
    try:
        for place in places:
            try:
                update_forecast(session, place)
            except LimitReached:
                raise
            except OpenMeteoError as e:
                session.rollback()
                failed += 1
                # the location is personal data: only its ID in the log
                log.error("location %s: no forecast: %s", place.id, e)
        budget = _Budget(MAX_HISTORY_COST)
        for place in places:
            since = first_readings[place.id]
            if since is None:
                continue
            for source in HISTORY:
                try:
                    update_history(session, place, source, since, budget)
                except LimitReached:
                    raise
                except OpenMeteoError as e:
                    session.rollback()
                    failed += 1
                    log.error("location %s: no %s: %s", place.id, source, e)
    except LimitReached:
        session.rollback()
        log.error("limit of Open-Meteo reached")
        return False
    except _BudgetUsedUp:
        session.rollback()
        log.info("rest of the history follows in the next run")
    log.info("%s locations, %s failures", len(places), failed)
    return failed == 0


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    with Session(engine) as session:
        if not update_weather(session):
            sys.exit(1)


if __name__ == "__main__":
    main()
