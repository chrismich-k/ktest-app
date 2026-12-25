import type { DayCurve } from "@/lib/api";
import { formatNumber } from "@/lib/format";
import { toLocalTime } from "@/lib/meter-readings";

// A series of a chart; without a colour it is only listed, not drawn.
export type Series = {
  key: string;
  name: string;
  // for table headings: with soft hyphens
  wrapped?: string;
  color?: string;
};

// Null where data is missing.
export type HourRow = { start: string; values: Record<string, number | null> };

export const formatKwh = (value: number | null) =>
  value === null ? "–" : `${formatNumber(Math.round(value * 100) / 100)} kWh`;

export const hourOf = (time: string) =>
  Number(toLocalTime(new Date(time)).slice(11, 13));

// Grid lines at round values, about four, for bars up to `up` above and
// `down` below zero.
export function scale(up: number, down: number) {
  const step =
    [0.1, 0.2, 0.25, 0.5, 1, 2, 5].find((s) => (up + down) / s <= 4) ?? 10;
  const steps = (max: number) => Math.ceil(max / step - 1e-9);
  const above = Math.max(1, steps(up));
  const below = steps(down);
  return {
    top: above * step,
    bottom: below * step,
    ticks: Array.from(
      { length: above + below + 1 },
      (_, i) => (i - below) * step,
    ).filter((tick) => tick !== 0),
  };
}

// The production meter may show tenths of a kWh only and is not read in the
// same second as the other one, so an hour can have a little more fed in than
// produced. More than this is a wrong reading.
const TOLERANCE_KWH = 0.5;

// What the household used: from its own roof and from the grid. Hours
// without readings of all three meters stay empty.
export function consumptionRows(hours: DayCurve["hours"]): HourRow[] {
  return hours.map(({ start, metered_kwh, feed_in_kwh, grid_import_kwh }) => {
    if (
      metered_kwh === null ||
      feed_in_kwh === null ||
      grid_import_kwh === null ||
      metered_kwh - feed_in_kwh < -TOLERANCE_KWH
    )
      return {
        start,
        values: { own: null, import: null, consumption: null, feed_in: null },
      };
    const own = Math.max(0, metered_kwh - feed_in_kwh);
    return {
      start,
      values: {
        own,
        import: grid_import_kwh,
        consumption: own + grid_import_kwh,
        feed_in: feed_in_kwh,
      },
    };
  });
}

// Sums of the day up to the last hour with data; null if one before it is
// missing. Own use comes from the sums of the meters: hours cut off at zero
// would add up to too much.
export function consumptionTotals(hours: DayCurve["hours"]) {
  const rows = consumptionRows(hours);
  const count = rows.findLastIndex((row) => row.values.own !== null) + 1;
  if (count === 0 || rows.slice(0, count).some((row) => row.values.own === null))
    return null;
  const sum = (key: "metered_kwh" | "feed_in_kwh" | "grid_import_kwh") =>
    hours.slice(0, count).reduce((total, hour) => total + hour[key]!, 0);
  const own = Math.max(0, sum("metered_kwh") - sum("feed_in_kwh"));
  const consumption = own + sum("grid_import_kwh");
  return {
    values: {
      own,
      import: sum("grid_import_kwh"),
      consumption,
      feed_in: sum("feed_in_kwh"),
    } as Record<string, number>,
    // of the consumption
    ownShare: consumption > 0 ? own / consumption : null,
    // the hour the sums end at, if the day is not complete
    until: count < hours.length ? hourOf(hours[count].start) : null,
  };
}
