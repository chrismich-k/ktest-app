"""Energy between points in time, from the states of a meter."""

from bisect import bisect_left
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

LOCAL_TIME = ZoneInfo("Europe/Berlin")
# longest time between readings in which the energy is spread evenly
MAX_GAP = timedelta(minutes=45)


def midnight(day: date) -> datetime:
    """Start of the local day, in UTC: the difference of two local times
    ignores summer time."""
    start = datetime.combine(day, datetime.min.time(), LOCAL_TIME)
    return start.astimezone(UTC)


def hour_bounds(first: datetime, last: datetime) -> list[datetime]:
    hours = round((last - first).total_seconds() / 3600)
    return [first + timedelta(hours=i) for i in range(hours + 1)]


def energy_between(
    states: list[tuple[datetime, float]],
    bounds: list[datetime],
    max_gap: timedelta = MAX_GAP,
) -> list[float | None]:
    """Between each two of the bounds, from readings in the order of their
    times; None where readings are missing."""
    times = [time for time, _ in states]

    def counter(t: datetime) -> float | None:
        i = bisect_left(times, t)
        if i < len(states) and times[i] == t:
            return states[i][1]
        if i == 0 or i == len(states):
            return None
        (t0, e0), (t1, e1) = states[i - 1], states[i]
        if e0 == e1:
            # the meter stood still, e.g. at night, also over long gaps
            return e0
        if t1 - t0 > max_gap:
            return None
        return e0 + (e1 - e0) * ((t - t0) / (t1 - t0))

    counters = [counter(t) for t in bounds]
    return [
        None if a is None or b is None else round(b - a, 3)
        for a, b in zip(counters, counters[1:], strict=False)
    ]
