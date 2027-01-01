import type { DayCurve, Days } from "@/lib/api";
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

// An hour, a day or a month; null where data is missing.
export type Row = {
  start: string;
  values: Record<string, number | null>;
  // how many days of a month the values are for, if not all of them
  days?: number;
};

// How a chart and its table name the rows.
export type Labels = {
  column: string;
  name: (row: Row) => string;
  cell: (row: Row) => string;
  tick: (row: Row) => string;
};

// computed and metered production, by their names in the API
type ProductionSeries = Series & {
  key: "metered_kwh" | "computed_kwh" | "forecast_kwh";
};

const MEASURED: ProductionSeries = {
  key: "metered_kwh",
  name: "Gemessen",
  color: "bg-series-1",
};
const COMPUTED: ProductionSeries = {
  key: "computed_kwh",
  name: "Berechnet",
  color: "bg-series-2",
};
const FORECAST: ProductionSeries = {
  key: "forecast_kwh",
  name: "Prognose",
  color: "bg-series-3",
};
const OWN: Series = {
  key: "own",
  name: "Eigenverbrauch",
  wrapped: "Eigen\u00adverbrauch",
  color: "bg-series-3",
};
const IMPORT: Series = {
  key: "import",
  name: "Netzbezug",
  wrapped: "Netz\u00adbezug",
  color: "bg-series-2",
};
const FEED_IN: Series = {
  key: "feed_in",
  name: "Einspeisung",
  wrapped: "Ein\u00adspeisung",
  color: "bg-series-1",
};
// With a battery own use has two parts, and what the house did not use at
// once went into the battery or the grid. The battery has one colour: above
// zero is what came out of it, below what went in.
const DIRECT: Series = {
  key: "direct",
  name: "Direkt vom Dach",
  color: OWN.color,
};
const FROM_BATTERY: Series = {
  key: "from_battery",
  name: "Aus dem Akku",
  color: "bg-series-4",
};
const TO_BATTERY: Series = {
  key: "charge",
  name: "In den Akku",
  color: "bg-series-4",
};
export const PRODUCTION = [MEASURED, COMPUTED, FORECAST];
// three bars for each day of a month would be too thin on a phone
export const MONTH_BARS = [MEASURED, COMPUTED];
export const MONTH_PRODUCTION: ProductionSeries[] = [
  ...MONTH_BARS,
  { key: FORECAST.key, name: FORECAST.name },
];
// The bars of the consumption, the ones next to zero first, and what its
// legend and table list.
export function consumptionSeries(hasBattery: boolean) {
  const up = hasBattery ? [DIRECT, FROM_BATTERY, IMPORT] : [OWN, IMPORT];
  const down = hasBattery ? [TO_BATTERY, FEED_IN] : [FEED_IN];
  const listed: Series[] = [
    { key: "consumption", name: "Verbrauch", wrapped: "Ver\u00adbrauch" },
    ...up,
    ...down,
  ];
  return { up, down, listed };
}

const CONSUMER_COLORS = ["bg-consumer-1", "bg-consumer-2", "bg-consumer-3"];
const MORE = "more";
const REST = "rest";

// The second bar of the consumption: which consumer used how much, and what
// nobody measured. Empty if none was measured in this period. Each consumer
// keeps its colour in all periods; those after the first three share one.
export function consumerSeries({ consumers, hours }: Curve): Series[] {
  const measured = consumers.filter(({ id }) =>
    hours.some((hour) => (hour.consumers_kwh[id] ?? null) !== null),
  );
  if (measured.length === 0) return [];
  const isMore = ({ id }: { id: string }) =>
    consumers.findIndex((c) => c.id === id) >= CONSUMER_COLORS.length;
  const more = measured.filter(isMore);
  return [
    ...measured
      .filter((consumer) => !isMore(consumer))
      .map(({ id, name }) => ({
        key: id,
        name,
        color: CONSUMER_COLORS[consumers.findIndex((c) => c.id === id)],
      })),
    ...(more.length > 0
      ? [
          {
            key: MORE,
            name: more.length === 1 ? more[0].name : "Weitere",
            color: "bg-consumer-more",
          },
        ]
      : []),
    { key: REST, name: "Übriges", color: "bg-consumer-rest" },
  ];
}

// Values of these series. The rest includes what consumers used while their
// own readings are missing. It is never below zero: a plug is not read in the
// same second as the meters.
function consumerParts(
  consumers: Curve["consumers"],
  used: Record<string, number | null>,
  consumption: number,
) {
  const sum = (list: Curve["consumers"]) => {
    const known = list.flatMap(({ id }) => used[id] ?? []);
    return known.length > 0 ? known.reduce((a, b) => a + b, 0) : null;
  };
  return {
    ...used,
    [MORE]: sum(consumers.slice(CONSUMER_COLORS.length)),
    [REST]: Math.max(0, consumption - (sum(consumers) ?? 0)),
  };
}

export const formatKwh = (value: number | null) =>
  value === null ? "–" : `${formatNumber(Math.round(value * 100) / 100)} kWh`;

const dateText = (day: string, options: Intl.DateTimeFormatOptions) =>
  new Date(`${day}T12:00:00Z`).toLocaleDateString("de-DE", {
    ...options,
    timeZone: "UTC",
  });

export const weekday = (day: string) => dateText(day, { weekday: "short" });

export const dayName = (day: string) =>
  dateText(day, { day: "2-digit", month: "2-digit", year: "numeric" });

export const monthName = (month: string) =>
  dateText(`${month}-01`, { month: "long", year: "numeric" });

export const hourOf = (time: string) =>
  Number(toLocalTime(new Date(time)).slice(11, 13));

export const HOURS: Labels = {
  column: "Stunde",
  name: ({ start }) => `${hourOf(start)} bis ${(hourOf(start) + 1) % 24} Uhr`,
  cell: ({ start }) => `${hourOf(start)} Uhr`,
  tick: ({ start }) => `${hourOf(start)}`,
};

export const DAYS: Labels = {
  column: "Tag",
  name: ({ start }) => `${weekday(start)}, ${dayName(start)}`,
  cell: ({ start }) => `${weekday(start)}, ${Number(start.slice(8))}.`,
  tick: ({ start }) => `${Number(start.slice(8))}`,
};

const daysText = (days: number) => (days === 1 ? "1 Tag" : `${days} Tage`);

export const MONTHS: Labels = {
  column: "Monat",
  name: ({ start, days }) =>
    `${monthName(start)}${days === undefined ? "" : ` (${daysText(days)})`}`,
  cell: ({ start, days }) =>
    `${dateText(`${start}-01`, { month: "long" })}${days === undefined ? "" : ` (${daysText(days)})`}`,
  tick: ({ start }) =>
    dateText(`${start}-01`, { month: "short" }).slice(0, 3),
};

// Grid lines at round values, about four, for bars up to `up` above and
// `down` below zero.
export function scale(up: number, down: number) {
  const step =
    [0.1, 0.2, 0.25, 0.5, 1, 2, 5, 10, 20, 50, 100, 200, 500, 1000].find(
      (s) => (up + down) / s <= 4,
    ) ?? 2000;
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

export type Curve = Pick<DayCurve, "hours" | "has_battery" | "consumers">;
type Hour = DayCurve["hours"][number];

// What the PV system gave to the house and the grid: with a battery not all
// it produced at that time, or more. Null if a reading is missing.
function supplied(hour: Hour, hasBattery: boolean) {
  if (!hasBattery) return hour.metered_kwh;
  const { metered_kwh, battery_charge_kwh, battery_discharge_kwh } = hour;
  return metered_kwh === null ||
    battery_charge_kwh === null ||
    battery_discharge_kwh === null
    ? null
    : metered_kwh - battery_charge_kwh + battery_discharge_kwh;
}

// Own use by where it came from. Nobody measures whether energy of the
// battery went into the house or the grid: it counts for the house, up to
// all of its own use.
function ownParts(own: number, discharge: number | null) {
  const fromBattery = Math.min(own, discharge ?? 0);
  return { direct: own - fromBattery, from_battery: fromBattery };
}

// What the household used: from its own PV system and from the grid. Hours
// without readings of all meters stay empty.
export function consumptionRows({
  hours,
  has_battery,
  consumers,
}: Curve): Row[] {
  return hours.map((hour) => {
    const { start, feed_in_kwh, grid_import_kwh } = hour;
    const supply = supplied(hour, has_battery);
    if (
      supply === null ||
      feed_in_kwh === null ||
      grid_import_kwh === null ||
      supply - feed_in_kwh < -TOLERANCE_KWH
    )
      return {
        start,
        values: {
          own: null,
          direct: null,
          from_battery: null,
          import: null,
          consumption: null,
          feed_in: null,
          charge: null,
          ...Object.fromEntries(
            [...consumers.map(({ id }) => id), MORE, REST].map((key) => [
              key,
              null,
            ]),
          ),
        },
      };
    const own = Math.max(0, supply - feed_in_kwh);
    return {
      start,
      values: {
        own,
        ...ownParts(own, hour.battery_discharge_kwh),
        import: grid_import_kwh,
        consumption: own + grid_import_kwh,
        feed_in: feed_in_kwh,
        charge: hour.battery_charge_kwh,
        ...consumerParts(
          consumers,
          hour.consumers_kwh,
          own + grid_import_kwh,
        ),
      },
    };
  });
}

// Sums of the day up to the last hour with data; null if one before it is
// missing. Own use comes from the sums of the meters: hours cut off at zero
// would add up to too much.
export function consumptionTotals(curve: Curve) {
  const { hours, has_battery, consumers } = curve;
  const rows = consumptionRows(curve);
  const count = rows.findLastIndex((row) => row.values.own !== null) + 1;
  if (count === 0 || rows.slice(0, count).some((row) => row.values.own === null))
    return null;
  const sum = (value: (hour: Hour) => number | null) =>
    hours.slice(0, count).reduce((total, hour) => total + (value(hour) ?? 0), 0);
  const fedIn = sum((hour) => hour.feed_in_kwh);
  const imported = sum((hour) => hour.grid_import_kwh);
  const own = Math.max(0, sum((hour) => supplied(hour, has_battery)) - fedIn);
  const consumption = own + imported;
  const used = Object.fromEntries(
    consumers.map(({ id }) => [
      id,
      hours
        .slice(0, count)
        .some((hour) => (hour.consumers_kwh[id] ?? null) !== null)
        ? sum((hour) => hour.consumers_kwh[id])
        : null,
    ]),
  );
  return {
    values: {
      own,
      ...ownParts(own, sum((hour) => hour.battery_discharge_kwh)),
      import: imported,
      consumption,
      feed_in: fedIn,
      charge: sum((hour) => hour.battery_charge_kwh),
      ...consumerParts(consumers, used, consumption),
    } as Record<string, number | null>,
    // of the consumption
    ownShare: consumption > 0 ? own / consumption : null,
    // the hour the sums end at, if the day is not complete
    until: count < hours.length ? hourOf(hours[count].start) : null,
  };
}

// The days of a month or a year in the form of a day's hours.
export const daysAsCurve = ({
  days,
  has_battery,
  consumers,
}: Days): Curve => ({
  has_battery,
  consumers,
  hours: days.map(({ day, ...values }) => ({ start: day, ...values })),
});

// Sums of the days with readings of all meters, and how many these are; null
// without such a day.
export function daysTotals(period: Days) {
  const curve = daysAsCurve(period);
  const complete = consumptionRows(curve).map(({ values }) => values.own !== null);
  const totals = consumptionTotals({
    ...curve,
    hours: curve.hours.filter((_, i) => complete[i]),
  });
  return totals && { ...totals, days: complete.filter(Boolean).length };
}

// What electricity cost and own use saved in these hours or days, which all
// have a price; `basePrice` is that of all of them. Own use comes from the
// sums for each price, for the reason given at consumptionTotals.
function gridCosts(curve: Curve, basePrice: number) {
  let imported = 0;
  let saved = 0;
  for (const price of new Set(curve.hours.map((h) => h.energy_price_ct))) {
    const hours = curve.hours.filter((h) => h.energy_price_ct === price);
    const values = consumptionTotals({ ...curve, hours })?.values;
    imported += ((values?.import ?? 0) * (price ?? 0)) / 100;
    saved += ((values?.own ?? 0) * (price ?? 0)) / 100;
  }
  return { imported, basePrice, saved, total: imported + basePrice };
}

// What was paid for the energy fed in; the hours or days all have a tariff.
function feedInPayment(hours: Hour[]) {
  let energy = 0;
  let paid = 0;
  for (const { feed_in_kwh, feed_in_tariff_ct } of hours) {
    energy += feed_in_kwh ?? 0;
    paid += ((feed_in_kwh ?? 0) * (feed_in_tariff_ct ?? 0)) / 100;
  }
  return { energy, paid };
}

// The same for energy that was not fed in, as the grid operator counts it:
// production less feed-in, whatever went through a battery. Null if none of
// the hours or days has a tariff for it.
function ownUsePayment(hours: Hour[]) {
  const withTariff = hours.filter((hour) => hour.own_use_tariff_ct !== null);
  if (withTariff.length === 0) return null;
  let energy = 0;
  let paid = 0;
  for (const tariff of new Set(withTariff.map((h) => h.own_use_tariff_ct))) {
    const sum = withTariff
      .filter((hour) => hour.own_use_tariff_ct === tariff)
      .reduce(
        (total, { metered_kwh, feed_in_kwh }) =>
          total + (metered_kwh ?? 0) - (feed_in_kwh ?? 0),
        0,
      );
    energy += Math.max(0, sum);
    paid += (Math.max(0, sum) * (tariff ?? 0)) / 100;
  }
  return { energy, paid };
}

// Where the energy of a consumer came from and what its part from the grid
// cost, in the hours or days with readings of all meters.
export type ConsumerShare = {
  id: string;
  name: string;
  used: number;
  // parts of 1, of the energy whose source is known
  roof: number;
  battery: number;
  grid: number;
  // in euros, without the base price; null without any price
  cost: number | null;
  // some of its energy has no known source or no price
  isPartial: boolean;
};

// as the readings are rounded
const ROUNDING = 0.01;

export function consumerShares(curve: Curve): ConsumerShare[] {
  const rows = consumptionRows(curve);
  const hours = curve.hours.filter((_, i) => rows[i].values.own !== null);
  return curve.consumers.flatMap(({ id, name }) => {
    let [used, roof, battery, grid, cost, priced] = [0, 0, 0, 0, 0, 0];
    for (const hour of hours) {
      used += hour.consumers_kwh[id] ?? 0;
      const sources = hour.consumers_sources[id];
      if (!sources) continue;
      roof += sources.roof_kwh;
      battery += sources.battery_kwh;
      grid += sources.grid_kwh;
      if (hour.energy_price_ct === null) continue;
      priced += sources.roof_kwh + sources.battery_kwh + sources.grid_kwh;
      cost += (sources.grid_kwh * hour.energy_price_ct) / 100;
    }
    const known = roof + battery + grid;
    if (known <= 0) return [];
    return {
      id,
      name,
      used,
      roof: roof / known,
      battery: battery / known,
      grid: grid / known,
      cost: priced > 0 ? cost : null,
      isPartial:
        known < used * (1 - ROUNDING) - ROUNDING ||
        (priced > 0 && priced < known * (1 - ROUNDING)),
    };
  });
}

// In euros; null without a price or tariff.
export type Money = {
  grid: ReturnType<typeof gridCosts> | null;
  feedIn: ReturnType<typeof feedInPayment> | null;
  ownUse: ReturnType<typeof ownUsePayment>;
};

// Of the hours the sums of consumptionTotals are for, but with the base price
// of the whole day.
export function dayMoney(curve: DayCurve): Money {
  if (!consumptionTotals(curve)) return { grid: null, feedIn: null, ownUse: null };
  const rows = consumptionRows(curve);
  const hours = curve.hours.filter((_, i) => rows[i].values.own !== null);
  return {
    grid:
      curve.base_price_eur === null
        ? null
        : gridCosts({ ...curve, hours }, curve.base_price_eur),
    feedIn: hours.some((hour) => hour.feed_in_tariff_ct === null)
      ? null
      : feedInPayment(hours),
    ownUse: ownUsePayment(hours),
  };
}

// Of the days with readings of all meters, and how many of these have no
// price or tariff and are left out.
export function daysMoney(period: Days) {
  const curve = daysAsCurve(period);
  const rows = consumptionRows(curve);
  const isComplete = rows.map(({ values }) => values.own !== null);
  const count = isComplete.filter(Boolean).length;
  const priced = curve.hours.filter(
    (day, i) => isComplete[i] && day.energy_price_ct !== null,
  );
  const paid = curve.hours.filter(
    (day, i) => isComplete[i] && day.feed_in_tariff_ct !== null,
  );
  const basePrice = period.days.reduce(
    (sum, day, i) => sum + (isComplete[i] ? (day.base_price_eur ?? 0) : 0),
    0,
  );
  return {
    grid:
      priced.length > 0 ? gridCosts({ ...curve, hours: priced }, basePrice) : null,
    feedIn: paid.length > 0 ? feedInPayment(paid) : null,
    ownUse: ownUsePayment(paid),
    withoutPrice: count - priced.length,
    withoutTariff: count - paid.length,
  };
}

// Sums of the produced energy. Computed ones only if they cover the metered
// days: sums of different days would look like a deviation.
export function productionTotals({ days }: Days) {
  const metered = days.filter((day) => day.metered_kwh !== null);
  const sum = (key: "metered_kwh" | "computed_kwh" | "forecast_kwh") =>
    metered.length === 0 || metered.some((day) => day[key] === null)
      ? null
      : metered.reduce((total, day) => total + (day[key] ?? 0), 0);
  return {
    metered_kwh: sum("metered_kwh"),
    computed_kwh: sum("computed_kwh"),
    forecast_kwh: sum("forecast_kwh"),
  };
}

export const productionRows = ({ days }: Days): Row[] =>
  days.map((day) => ({
    start: day.day,
    values: Object.fromEntries(PRODUCTION.map(({ key }) => [key, day[key]])),
  }));

// The twelve months of a year, each with its days.
function monthsOf(year: Days) {
  const starts = [...new Set(year.days.map(({ day }) => day.slice(0, 7)))];
  return starts.map((start) => ({
    start,
    month: {
      ...year,
      days: year.days.filter(({ day }) => day.startsWith(start)),
    },
  }));
}

// `days` of a row, only if some are missing and some are there
const partly = (count: number, { days }: Days) =>
  count > 0 && count < days.length ? count : undefined;

// The sums that the month itself shows, for each month of a year.
export const yearProductionRows = (year: Days): Row[] =>
  monthsOf(year).map(({ start, month }) => ({
    start,
    values: productionTotals(month),
    days: partly(
      month.days.filter((day) => day.metered_kwh !== null).length,
      month,
    ),
  }));

export const yearConsumptionRows = (year: Days): Row[] =>
  monthsOf(year).map(({ start, month }) => {
    const totals = daysTotals(month);
    return {
      start,
      // without a day with all readings the values of each day are null
      values: totals?.values ?? consumptionRows(daysAsCurve(month))[0].values,
      days: partly(totals?.days ?? 0, month),
    };
  });
