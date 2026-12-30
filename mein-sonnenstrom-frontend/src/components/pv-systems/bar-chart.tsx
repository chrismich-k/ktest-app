import { useRef, useState } from "react";
import { formatNumber } from "@/lib/format";
import {
  formatKwh,
  scale,
  type Labels,
  type Row,
  type Series,
} from "@/lib/energy-curves";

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

// Bars for each row, an hour or a day: those of `up` side by side, or stacked
// with the first one at the bottom; those of `down` hang below zero, always
// stacked, the first one at the top. `listed` is what the tooltip shows. With
// `onPick` a click on a row picks it.
export function BarChart({
  rows,
  labels,
  up,
  down,
  listed,
  stacked = false,
  onPick,
}: {
  rows: Row[];
  labels: Labels;
  up: Series[];
  down?: Series[];
  listed: Series[];
  stacked?: boolean;
  onPick?: (row: Row) => void;
}) {
  const [active, setActive] = useState<number>();
  // a finger has no hover: its first tap shows the values, the second picks
  const tapped = useRef(false);
  const sum = ({ values }: Row, series: Series[]) =>
    series.reduce((total, { key }) => total + (values[key] ?? 0), 0);
  const heights = rows.map((row) =>
    stacked
      ? sum(row, up)
      : Math.max(...up.map(({ key }) => row.values[key] ?? 0)),
  );
  const { top, bottom, ticks } = scale(
    Math.max(0.1, ...heights),
    down ? Math.max(0, ...rows.map((row) => sum(row, down))) : 0,
  );
  const range = top + bottom;
  const zero = (bottom / range) * 100;
  const every = Math.ceil(rows.length / 12);
  const gap = rows.length > 24 ? "gap-px" : "gap-[2px]";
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
              role={onPick ? "button" : "img"}
              aria-label={`${labels.name(row)}: ${listed
                .map(({ key, name }) => `${name} ${formatKwh(row.values[key])}`)
                .join(", ")}`}
              onMouseEnter={() => setActive(i)}
              onFocus={() => setActive(i)}
              onBlur={() => setActive(undefined)}
              onPointerDown={({ pointerType }) => {
                tapped.current = pointerType === "touch" && active !== i;
              }}
              onClick={() => {
                if (!tapped.current) onPick?.(row);
              }}
              onKeyDown={(event) => {
                if (!onPick || (event.key !== "Enter" && event.key !== " "))
                  return;
                event.preventDefault(); // no scrolling
                onPick(row);
              }}
              className={`flex h-full flex-1 flex-col items-center outline-none focus-visible:bg-muted ${active === i ? "bg-muted" : ""} ${onPick ? "cursor-pointer" : ""}`}
            >
              {/* a width in percent refers to the row, padding would not */}
              <div
                className={`flex w-4/5 ${gap} ${stacked ? "flex-col-reverse items-center" : "items-end justify-center"}`}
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
                  className={`flex w-4/5 ${gap} flex-col items-center`}
                  style={{ height: `${zero}%` }}
                >
                  {down.map(({ key, color }) => (
                    <Bar
                      key={key}
                      value={row.values[key]}
                      max={bottom}
                      color={color}
                      className="w-full max-w-6 shrink last:rounded-b"
                    />
                  ))}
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
            // beside the row, but on narrow screens never beyond the edge:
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
            <p className="font-medium">{labels.name(shown)}</p>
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
            {i % every === 0 ? labels.tick(row) : ""}
          </span>
        ))}
      </div>
    </div>
  );
}

export function ValueTable({
  rows,
  labels,
  listed,
  onPick,
}: {
  rows: Row[];
  labels: Labels;
  listed: Series[];
  onPick?: (row: Row) => void;
}) {
  return (
    <div className="relative overflow-x-auto">
      <table className="w-full text-xs sm:text-sm">
        <thead className="text-muted-foreground">
          <tr>
            <th scope="col" className="py-1 text-left align-bottom font-normal">
              {labels.column}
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
              <td className="py-1">
                {onPick ? (
                  <button
                    type="button"
                    className="cursor-pointer whitespace-nowrap underline"
                    onClick={() => onPick(row)}
                  >
                    {labels.cell(row)}
                  </button>
                ) : (
                  labels.cell(row)
                )}
              </td>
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

// `totals` are the sums of all rows, null where some are missing.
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
