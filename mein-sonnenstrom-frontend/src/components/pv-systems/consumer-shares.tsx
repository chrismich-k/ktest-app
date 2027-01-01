import { consumerShares, formatKwh, type Curve } from "@/lib/energy-curves";
import { formatEuros } from "@/lib/format";

const percent = (share: number) => `${Math.round(share * 100)} %`;

// For each consumer where its energy came from and what it cost; nothing
// without consumers or without readings of all meters. The colours are those
// of the sources in the chart.
export function ConsumerShares({ curve }: { curve: Curve }) {
  const shares = consumerShares(curve);
  if (shares.length === 0) return null;
  const hasCost = shares.some(({ cost }) => cost !== null);
  const heading = "py-1 pl-2 text-right align-bottom font-normal";
  const cell = "py-1.5 pl-2 text-right align-top whitespace-nowrap tabular-nums";
  return (
    <div className="space-y-2">
      <h5 className="font-medium">Woher der Strom deiner Verbraucher kam</h5>
      <div className="relative overflow-x-auto">
        <table className="w-full text-xs sm:text-sm">
          <thead className="text-muted-foreground">
            <tr>
              <th
                scope="col"
                className="py-1 text-left align-bottom font-normal"
              >
                Verbraucher
              </th>
              <th scope="col" className={heading}>
                Dach
              </th>
              {curve.has_battery && (
                <th scope="col" className={heading}>
                  Akku
                </th>
              )}
              <th scope="col" className={heading}>
                Netz
              </th>
              {hasCost && (
                <th scope="col" className={heading}>
                  Kosten
                </th>
              )}
            </tr>
          </thead>
          <tbody className="divide-y border-t">
            {shares.map(
              ({ id, name, used, roof, battery, grid, cost, isPartial }) => (
                <tr key={id}>
                  <th
                    scope="row"
                    className="w-1/2 py-1.5 text-left font-normal"
                  >
                    <span className="break-words">{name}</span>{" "}
                    <span className="whitespace-nowrap text-muted-foreground tabular-nums">
                      {formatKwh(used)}
                      {isPartial && " *"}
                    </span>
                    <span
                      aria-hidden="true"
                      className="mt-1 flex h-2 overflow-hidden rounded-sm"
                    >
                      {[
                        { part: roof, color: "bg-series-3" },
                        { part: battery, color: "bg-series-4" },
                        { part: grid, color: "bg-series-2" },
                      ].map(({ part, color }) => (
                        <span
                          key={color}
                          className={color}
                          style={{ width: `${part * 100}%` }}
                        />
                      ))}
                    </span>
                  </th>
                  <td className={cell}>{percent(roof)}</td>
                  {curve.has_battery && (
                    <td className={cell}>{percent(battery)}</td>
                  )}
                  <td className={cell}>{percent(grid)}</td>
                  {hasCost && (
                    <td className={cell}>
                      {cost === null ? "–" : formatEuros(cost)}
                    </td>
                  )}
                </tr>
              ),
            )}
          </tbody>
        </table>
      </div>
      <p className="text-xs text-muted-foreground">
        Geschätzt: Wir nehmen an, dass jeder Verbraucher in jeder Stunde
        denselben Strommix bekam wie der ganze Haushalt.
        {hasCost &&
          " Kosten: nur der Strom aus dem Netz, ohne Grundpreis und ohne entgangene Einspeisevergütung."}
        {shares.some(({ isPartial }) => isPartial) &&
          ` * Für einen Teil fehlen Zählerstände${hasCost ? " oder der Strompreis" : ""}; Anteile${hasCost ? " und Kosten" : ""} gelten nur für den Rest.`}
      </p>
    </div>
  );
}
