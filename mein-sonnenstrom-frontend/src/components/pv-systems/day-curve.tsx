import { useState } from "react";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useDayCurve, type DayCurve, type PvSystem } from "@/lib/api";
import { formatNumber } from "@/lib/format";
import { toLocalTime } from "@/lib/meter-readings";

type Hour = DayCurve["hours"][number];

const SERIES = [
  { key: "metered_kwh", name: "Gemessen", color: "bg-series-1" },
  { key: "computed_kwh", name: "Berechnet", color: "bg-series-2" },
  { key: "forecast_kwh", name: "Prognose", color: "bg-series-3" },
] as const;

const kwh = (value: number | null) =>
  value === null ? "–" : `${formatNumber(Math.round(value * 100) / 100)} kWh`;

const hourOf = (time: string) =>
  Number(toLocalTime(new Date(time)).slice(11, 13));

const dayName = (day: string) =>
  new Date(`${day}T12:00:00Z`).toLocaleDateString("de-DE", {
    weekday: "short",
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    timeZone: "UTC",
  });

// grid lines at round values, at most four
function scale(max: number) {
  const step = [0.1, 0.2, 0.25, 0.5, 1, 2, 5].find((s) => max / s <= 4) ?? 10;
  const top = Math.max(step, Math.ceil(max / step - 1e-9) * step);
  return {
    top,
    ticks: Array.from({ length: top / step }, (_, i) => (i + 1) * step),
  };
}

// the hours with sun, and one around them
function visible(hours: Hour[]) {
  const lit = hours.flatMap((hour, i) =>
    SERIES.some(({ key }) => (hour[key] ?? 0) > 0.005) ? [i] : [],
  );
  if (lit.length === 0) return hours;
  return hours.slice(Math.max(lit[0] - 1, 0), lit[lit.length - 1] + 2);
}

// a series' sum if no hour of the day misses it
function total(hours: Hour[], key: (typeof SERIES)[number]["key"]) {
  if (hours.some((hour) => hour[key] === null)) return null;
  return hours.reduce((sum, hour) => sum + (hour[key] ?? 0), 0);
}

function Chart({ curve }: { curve: DayCurve }) {
  const [active, setActive] = useState<number>();
  const hours = visible(curve.hours);
  const max = Math.max(
    0.1,
    ...hours.flatMap((hour) => SERIES.map(({ key }) => hour[key] ?? 0)),
  );
  const { top, ticks } = scale(max);
  const every = hours.length > 12 ? 2 : 1;
  const shown = active === undefined ? undefined : hours[active];
  return (
    <div className="relative pt-2 pl-8">
      <div className="relative h-40" onMouseLeave={() => setActive(undefined)}>
        {ticks.map((tick) => (
          <div
            key={tick}
            className="absolute inset-x-0 border-t border-border"
            style={{ bottom: `${(tick / top) * 100}%` }}
          >
            <span className="absolute -top-2 -left-8 w-7 text-right text-[10px] text-muted-foreground tabular-nums">
              {formatNumber(tick)}
            </span>
          </div>
        ))}
        <div className="absolute inset-0 flex items-end border-b border-muted-foreground/60">
          {hours.map((hour, i) => {
            const from = hourOf(hour.start);
            return (
              <div
                key={hour.start}
                tabIndex={0}
                role="img"
                aria-label={`${from} bis ${(from + 1) % 24} Uhr: ${SERIES.map(
                  ({ key, name }) => `${name} ${kwh(hour[key])}`,
                ).join(", ")}`}
                onMouseEnter={() => setActive(i)}
                onFocus={() => setActive(i)}
                onBlur={() => setActive(undefined)}
                className={`flex h-full flex-1 items-end justify-center outline-none focus-visible:bg-muted ${active === i ? "bg-muted" : ""}`}
              >
                {/* a width in percent refers to the hour, padding would not */}
                <div className="flex h-full w-4/5 items-end justify-center gap-[2px]">
                  {SERIES.map(({ key, color }) => (
                    <div
                      key={key}
                      className={`max-w-6 flex-1 rounded-t ${color}`}
                      style={{
                        height:
                          hour[key] === null
                            ? 0
                            : `${Math.max((hour[key] / top) * 100, hour[key] > 0 ? 1 : 0)}%`,
                      }}
                    />
                  ))}
                </div>
              </div>
            );
          })}
        </div>
        {shown && active !== undefined && (
          <div
            className={`pointer-events-none absolute top-0 z-10 rounded-md border bg-popover px-2 py-1.5 text-xs shadow-md ${active < hours.length / 2 ? "" : "-translate-x-full"}`}
            style={{
              left: `${((active + (active < hours.length / 2 ? 1 : 0)) / hours.length) * 100}%`,
            }}
          >
            <p className="font-medium">
              {hourOf(shown.start)} bis {(hourOf(shown.start) + 1) % 24} Uhr
            </p>
            {SERIES.map(({ key, name, color }) => (
              <p
                key={key}
                className="flex items-center gap-1.5 whitespace-nowrap"
              >
                <span className={`size-2 rounded-sm ${color}`} />
                {name}
                <span className="ml-auto pl-2 tabular-nums">
                  {kwh(shown[key])}
                </span>
              </p>
            ))}
          </div>
        )}
      </div>
      <div className="flex text-[10px] text-muted-foreground tabular-nums">
        {hours.map((hour, i) => (
          <span key={hour.start} className="flex-1 text-center">
            {i % every === 0 ? hourOf(hour.start) : ""}
          </span>
        ))}
      </div>
    </div>
  );
}

function HourTable({ curve }: { curve: DayCurve }) {
  const cell = "py-1 pl-2 text-right tabular-nums";
  return (
    <table className="w-full text-xs sm:text-sm">
      <thead className="text-muted-foreground">
        <tr>
          <th scope="col" className="py-1 text-left font-normal">
            Stunde
          </th>
          {SERIES.map(({ key, name }) => (
            <th
              key={key}
              scope="col"
              className="py-1 pl-2 text-right font-normal"
            >
              {name}
            </th>
          ))}
        </tr>
      </thead>
      <tbody className="divide-y border-t">
        {visible(curve.hours).map((hour) => (
          <tr key={hour.start}>
            <td className="py-1">{hourOf(hour.start)} Uhr</td>
            {SERIES.map(({ key }) => (
              <td key={key} className={cell}>
                {hour[key] === null
                  ? "–"
                  : formatNumber(Math.round(hour[key] * 100) / 100)}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

// Hours of a day with readings from a device; nothing without such a day.
export function DayCurveView({ system }: { system: PvSystem }) {
  const [day, setDay] = useState<string>();
  const [asTable, setAsTable] = useState(false);
  const { data: curve, isPlaceholderData } = useDayCurve(system, day);
  if (!curve) return null;
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        <h4 className="mr-auto font-medium">Tagesverlauf</h4>
        <Button
          variant="ghost"
          size="icon"
          aria-label="Tag davor"
          disabled={!curve.previous_day || isPlaceholderData}
          onClick={() => setDay(curve.previous_day ?? undefined)}
        >
          <ChevronLeft aria-hidden="true" />
        </Button>
        <span className="min-w-28 text-center tabular-nums">
          {dayName(curve.day)}
        </span>
        <Button
          variant="ghost"
          size="icon"
          aria-label="Tag danach"
          disabled={!curve.next_day || isPlaceholderData}
          onClick={() => setDay(curve.next_day ?? undefined)}
        >
          <ChevronRight aria-hidden="true" />
        </Button>
      </div>
      <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs">
        {SERIES.map(({ key, name, color }) => {
          const sum = total(curve.hours, key);
          return (
            <li key={key} className="flex items-center gap-1.5">
              <span className={`size-2.5 rounded-sm ${color}`} />
              {name}
              {sum !== null && (
                <span className="text-muted-foreground tabular-nums">
                  {kwh(sum)}
                </span>
              )}
            </li>
          );
        })}
      </ul>
      {asTable ? <HourTable curve={curve} /> : <Chart curve={curve} />}
      <p className="text-xs text-muted-foreground">
        kWh je Stunde. Gemessen: aus den Zählerständen deines Geräts. Berechnet:
        mit dem Wetter, das tatsächlich kam (Satellit, folgt nach etwa drei
        Tagen). Prognose: mit der Wettervorhersage vom Vortag. Wo Daten fehlen,
        fehlt der Balken.
      </p>
      <Button variant="ghost" size="sm" onClick={() => setAsTable(!asTable)}>
        {asTable ? "Als Diagramm" : "Als Tabelle"}
      </Button>
    </div>
  );
}
