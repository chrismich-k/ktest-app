import { useState } from "react";
import { formatNumber } from "@/lib/format";
import {
  formatKwh,
  hourOf,
  scale,
  type HourRow,
  type Series,
} from "@/lib/day-curve";

const hourName = (row: HourRow) =>
  `${hourOf(row.start)} bis ${(hourOf(row.start) + 1) % 24} Uhr`;

function Bar({
  value,
  max,
  color,
  className,
}: {
  value: number | null;
  max: number;
  color?: string;
  className: string;
}) {
  if (!value) return null;
  return (
    <div
      className={`${className} ${color}`}
      style={{ height: `${Math.max((value / max) * 100, 1)}%` }}
    />
  );
}

// Bars for each hour: those of `up` side by side, or stacked with the first
// one at the bottom; that of `down` hangs below zero. `listed` is what the
// tooltip shows.
export function HourChart({
  rows,
  up,
  down,
  listed,
  stacked = false,
}: {
  rows: HourRow[];
  up: Series[];
  down?: Series;
  listed: Series[];
  stacked?: boolean;
}) {
  const [active, setActive] = useState<number>();
  const heights = rows.map(({ values }) => {
    const bars = up.map(({ key }) => values[key] ?? 0);
    return stacked ? bars.reduce((a, b) => a + b, 0) : Math.max(...bars);
  });
  const { top, bottom, ticks } = scale(
    Math.max(0.1, ...heights),
    down ? Math.max(0, ...rows.map(({ values }) => values[down.key] ?? 0)) : 0,
  );
  const range = top + bottom;
  const zero = (bottom / range) * 100;
  const every = rows.length > 12 ? 2 : 1;
  const shown = active === undefined ? undefined : rows[active];
  return (
    <div className="relative pt-2 pl-8">
      <div
        className={`relative ${down ? "h-52" : "h-40"}`}
        onMouseLeave={() => setActive(undefined)}
      >
        {ticks.map((tick) => (
          <div
            key={tick}
            className="absolute inset-x-0 border-t border-border"
            style={{ bottom: `${((tick + bottom) / range) * 100}%` }}
          >
            <span className="absolute -top-2 -left-8 w-7 text-right text-[10px] text-muted-foreground tabular-nums">
              {formatNumber(Math.abs(tick))}
            </span>
          </div>
        ))}
        <div className="absolute inset-0 flex">
          {rows.map((row, i) => (
            <div
              key={row.start}
              tabIndex={0}
              role="img"
              aria-label={`${hourName(row)}: ${listed
                .map(({ key, name }) => `${name} ${formatKwh(row.values[key])}`)
                .join(", ")}`}
              onMouseEnter={() => setActive(i)}
              onFocus={() => setActive(i)}
              onBlur={() => setActive(undefined)}
              className={`flex h-full flex-1 flex-col items-center outline-none focus-visible:bg-muted ${active === i ? "bg-muted" : ""}`}
            >
              {/* a width in percent refers to the hour, padding would not */}
              <div
                className={`flex w-4/5 gap-[2px] ${stacked ? "flex-col-reverse items-center" : "items-end justify-center"}`}
                style={{ height: `${100 - zero}%` }}
              >
                {up.map(({ key, color }) =>
                  stacked ? (
                    <Bar
                      key={key}
                      value={row.values[key]}
                      max={top}
                      color={color}
                      className="w-full max-w-6 shrink last:rounded-t"
                    />
                  ) : (
                    // keeps its place without a value
                    <div
                      key={key}
                      className="flex h-full max-w-6 flex-1 items-end"
                    >
                      <Bar
                        value={row.values[key]}
                        max={top}
                        color={color}
                        className="w-full rounded-t"
                      />
                    </div>
                  ),
                )}
              </div>
              {down && bottom > 0 && (
                <div
                  className="flex w-4/5 items-start justify-center"
                  style={{ height: `${zero}%` }}
                >
                  <Bar
                    value={row.values[down.key]}
                    max={bottom}
                    color={down.color}
                    className="w-full max-w-6 rounded-b"
                  />
                </div>
              )}
            </div>
          ))}
        </div>
        <div
          className="pointer-events-none absolute inset-x-0 border-t border-muted-foreground/60"
          style={{ bottom: `${zero}%` }}
        />
        {shown && active !== undefined && (
          <div
            className="pointer-events-none absolute top-0 z-10 rounded-md border bg-popover px-2 py-1.5 text-xs shadow-md"
            // beside the hour, but on narrow screens never beyond the edge:
            // it is less than 12rem wide
            style={
              active < rows.length / 2
                ? {
                    left: `min(${((active + 1) / rows.length) * 100}%, 100% - 12rem)`,
                  }
                : {
                    right: `min(${(1 - active / rows.length) * 100}%, 100% - 12rem)`,
                  }
            }
          >
            <p className="font-medium">{hourName(shown)}</p>
            {listed.map(({ key, name, color }) => (
              <p
                key={key}
                className="flex items-center gap-1.5 whitespace-nowrap"
              >
                <span className={`size-2 rounded-sm ${color ?? ""}`} />
                {name}
                <span className="ml-auto pl-2 tabular-nums">
                  {formatKwh(shown.values[key])}
                </span>
              </p>
            ))}
          </div>
        )}
      </div>
      <div className="flex text-[10px] text-muted-foreground tabular-nums">
        {rows.map((row, i) => (
          <span key={row.start} className="flex-1 text-center">
            {i % every === 0 ? hourOf(row.start) : ""}
          </span>
        ))}
      </div>
    </div>
  );
}

export function HourTable({
  rows,
  listed,
}: {
  rows: HourRow[];
  listed: Series[];
}) {
  return (
    <div className="relative overflow-x-auto">
      <table className="w-full text-xs sm:text-sm">
        <thead className="text-muted-foreground">
          <tr>
            <th scope="col" className="py-1 text-left align-bottom font-normal">
              Stunde
            </th>
            {listed.map(({ key, name, wrapped }) => (
              <th
                key={key}
                scope="col"
                className="py-1 pl-2 text-right align-bottom font-normal"
              >
                {wrapped ?? name}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y border-t">
          {rows.map((row) => (
            <tr key={row.start}>
              <td className="py-1">{hourOf(row.start)} Uhr</td>
              {listed.map(({ key }) => {
                const value = row.values[key];
                return (
                  <td key={key} className="py-1 pl-2 text-right tabular-nums">
                    {value === null
                      ? "–"
                      : formatNumber(Math.round(value * 100) / 100)}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

// `totals` are the sums of the day, null where hours are missing.
export function Legend({
  listed,
  totals,
}: {
  listed: Series[];
  totals: Record<string, number | null>;
}) {
  return (
    <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs">
      {listed.map(({ key, name, color }) => (
        <li key={key} className="flex items-center gap-1.5">
          {color && <span className={`size-2.5 rounded-sm ${color}`} />}
          {name}
          {(totals[key] ?? null) !== null && (
            <span className="text-muted-foreground tabular-nums">
              {formatKwh(totals[key])}
            </span>
          )}
        </li>
      ))}
    </ul>
  );
}
