"""Where the energy of single consumers came from: the roof, the battery or
the grid.

Nobody measures that. Each consumer is taken to have the same mix as the whole
household in that hour. This needs hours: with the mix of a whole day, what
runs at night would seem to get energy from the roof.
"""

import uuid
from collections.abc import Callable
from datetime import datetime
from itertools import pairwise

from pydantic import BaseModel

from mein_sonnenstrom.api.models import Meter

# as in the page: the meters are not read in the same second, so a little more
# can be fed in than produced; more than this is a wrong reading
TOLERANCE_KWH = 0.5


class Sources(BaseModel):
    # straight from the roof
    roof_kwh: float
    battery_kwh: float
    grid_kwh: float


def _mix(
    made: float | None,
    fed: float | None,
    taken: float | None,
    charged: float | None,
    discharged: float | None,
) -> tuple[float, float, float] | None:
    """Shares of roof, battery and grid in what the household used; None if a
    reading is missing or nothing was used."""
    if (
        made is None
        or fed is None
        or taken is None
        or charged is None
        or discharged is None
    ):
        return None
    own = made - charged + discharged - fed
    if own < -TOLERANCE_KWH:
        return None
    own = max(0.0, own)
    used = own + taken
    if used <= 0:
        return None
    # the battery counts for the house, up to all of its own use
    battery = min(own, discharged)
    return (own - battery) / used, battery / used, taken / used


def household_mix(
    metered: Callable[[Meter], list[float | None]],
    bounds: list[datetime],
    battery_since: datetime | None,
) -> list[tuple[float, float, float] | None]:
    """Between each two of the bounds, which should be hours."""

    def battery(meter: Meter) -> list[float | None]:
        if battery_since is None:
            return [0.0] * (len(bounds) - 1)
        # nothing went through it before there was one
        return [
            0.0 if end <= battery_since else value
            for value, (_, end) in zip(
                metered(meter), pairwise(bounds), strict=True
            )
        ]

    return [
        _mix(*values)
        for values in zip(
            metered(Meter.PRODUCTION),
            metered(Meter.FEED_IN),
            metered(Meter.GRID_IMPORT),
            battery(Meter.BATTERY_CHARGE),
            battery(Meter.BATTERY_DISCHARGE),
            strict=True,
        )
    ]


def sources_of(
    used: list[float | None],
    mix: list[tuple[float, float, float] | None],
) -> Sources | None:
    """Sum of hours. Those where something is missing are left out, so it can
    be less than the consumer used; None without any other."""
    known = [
        (energy, shares)
        for energy, shares in zip(used, mix, strict=True)
        if energy is not None and shares is not None
    ]
    if not known:
        return None
    roof, battery, grid = (
        round(sum(energy * shares[i] for energy, shares in known), 4)
        for i in range(3)
    )
    return Sources(roof_kwh=roof, battery_kwh=battery, grid_kwh=grid)


type SourcesById = dict[uuid.UUID, Sources | None]
