import { useState } from "react";
import { Button } from "@/components/ui/button";
import { EnergyCurves } from "@/components/pv-systems/energy-curves";
import { useComparison, type PvSystem } from "@/lib/api";
import { formatDate, formatNumber } from "@/lib/format";
import { toLocalTime } from "@/lib/meter-readings";

const SHOWN = 8;

const day = (time: string) =>
  formatDate(toLocalTime(new Date(time)).slice(0, 10));

// "+12 %": metered compared with computed
function deviation(metered: number, computed: number | null) {
  if (computed === null || computed < 1) return "–";
  const percent = Math.round((metered / computed - 1) * 100);
  return `${percent > 0 ? "+" : ""}${percent + 0} %`;
}

// Only an extra: nothing is shown while loading, after an error or as long
// as there is nothing to compare.
export function ComparisonSection({ system }: { system: PvSystem }) {
  const { data: comparison } = useComparison(system);
  const [all, setAll] = useState(false);
  if (!comparison || system.arrays.length === 0) return null;

  const newestFirst = comparison.periods.toReversed();
  const shown = all ? newestFirst : newestFirst.slice(0, SHOWN);
  const heading = "py-1 pl-1.5 text-right align-bottom font-normal sm:pl-3";
  const cell = "py-2 pl-1.5 text-right align-top tabular-nums sm:pl-3";
  return (
    <section className="space-y-3 border-t pt-4">
      <h3 className="font-medium">Gemessen und berechnet</h3>
      <p>
        So viel hätte deine Anlage beim tatsächlichen Wetter nach unserer
        Rechnung liefern sollen.{" "}
        {comparison.is_calibrated ? (
          <>
            Am besten passt ein Anlagenfaktor von{" "}
            {formatNumber(Math.round(comparison.factor * 100) / 100)}
            {comparison.shading_deg >= 5 &&
              ` und eine Verschattung, solange die Sonne tiefer als etwa ${formatNumber(comparison.shading_deg)}° steht`}
            .
          </>
        ) : (
          "Für einen Abgleich brauchen wir noch mehr Zählerstände, bisher rechnen wir überwiegend mit typischen Werten."
        )}
      </p>
      <EnergyCurves system={system} />
      <h4 className="font-medium">Zwischen den Ablesungen</h4>
      <div className="relative overflow-x-auto">
        <table className="w-full text-xs sm:text-sm">
          <thead className="text-muted-foreground">
            <tr>
              <th
                scope="col"
                className="py-1 text-left align-bottom font-normal"
              >
                Zeitraum
              </th>
              <th scope="col" className={heading}>
                Gemessen
              </th>
              <th scope="col" className={heading}>
                Berechnet
              </th>
              <th scope="col" className={heading}>
                Unter&shy;schied
              </th>
            </tr>
          </thead>
          <tbody className="divide-y border-t">
            {shown.map((period) => (
              <tr key={period.start}>
                <td className="py-2 align-top">
                  {day(period.start)} bis {day(period.end)}
                </td>
                <td className={cell}>{formatNumber(period.metered_kwh)}</td>
                <td className={cell}>
                  {period.computed_kwh === null
                    ? "folgt"
                    : formatNumber(period.computed_kwh)}
                </td>
                <td className={cell}>
                  {period.is_outage
                    ? "keine Daten"
                    : deviation(period.metered_kwh, period.computed_kwh)}
                  {period.is_unusual && (
                    <span className="block text-xs text-amber-700 dark:text-amber-400">
                      auffällig
                    </span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="text-xs text-muted-foreground">
        Werte in kWh. Das Wetter der letzten Tage folgt nach etwa drei Tagen,
        bis dahin steht dort „folgt“. „Auffällig“ heißt: viel weiter daneben als
        üblich, zum Beispiel durch Schnee, einen Ausfall oder einen falsch
        abgelesenen Zähler. „Keine Daten“ heißt: Der Zähler hat sich kaum
        bewegt, obwohl das Wetter Strom erlaubt hätte. Solche Zeiträume lassen
        wir beim Abgleich weg, auch kurze Zeiträume direkt davor und danach.
        Wetterdaten:{" "}
        <a
          href="https://open-meteo.com/"
          target="_blank"
          rel="noreferrer"
          className="underline"
        >
          Open-Meteo
        </a>{" "}
        (
        <a
          href="https://creativecommons.org/licenses/by/4.0/"
          target="_blank"
          rel="noreferrer"
          className="underline"
        >
          CC BY 4.0
        </a>
        ), EUMETSAT CM SAF, ECMWF
      </p>
      {newestFirst.length > SHOWN && (
        <Button variant="ghost" size="sm" onClick={() => setAll(!all)}>
          {all
            ? "Weniger anzeigen"
            : `Alle ${formatNumber(newestFirst.length)} anzeigen`}
        </Button>
      )}
    </section>
  );
}
