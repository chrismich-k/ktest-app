import {
  errorMessage,
  useForecast,
  type Forecast,
  type PvSystem,
} from "@/lib/api"
import { formatNumber } from "@/lib/format"

const weekday = new Intl.DateTimeFormat("de-DE", {
  weekday: "short",
  day: "2-digit",
  month: "2-digit",
  timeZone: "UTC",
})

// as much as the clearest summer days bring: the bars show the season, too
const MAX_IRRADIATION = 8.5 // kWh per square metre and day
const MAX_YIELD = 6.5 // kWh per kWp and day

// the sun if nothing is known about the modules
const amount = (day: Forecast["days"][number]) =>
  day.energy_kwh === null
    ? `${formatNumber(Math.round(day.irradiation_kwh_m2 * 10) / 10)} kWh/m²`
    : `${formatNumber(day.energy_kwh)} kWh`

function Reliability({
  system,
  forecast,
}: {
  system: PvSystem
  forecast: Forecast
}) {
  if (system.arrays.length === 0)
    return (
      <p>Trage deine Module ein, dann siehst du den erwarteten Ertrag.</p>
    )
  const isIncomplete = system.arrays.some(
    (array) => array.tilt_deg === null || array.azimuth_deg === null,
  )
  return (
    <>
      <p>
        {forecast.is_calibrated
          ? "Abgeglichen mit deinen Zählerständen."
          : "Geschätzt mit typischen Werten. Mit Zählerständen deiner Erzeugung über mindestens einen Monat passt sich die Vorhersage an deine Anlage an."}
        {forecast.is_calibrated &&
          forecast.typical_error !== null &&
          ` Mit den Wetterprognosen vom jeweiligen Vortag hätte die Vorhersage bisher im Mittel etwa ${Math.round(forecast.typical_error * 100)} % neben deinem Zähler gelegen, gerechnet über Zeiträume bis fünf Wochen. Einzelne Tage und Tage weiter in der Zukunft sind unsicherer.`}
      </p>
      {isIncomplete && (
        <p>
          Neigung oder Ausrichtung fehlt. Gerechnet wird dort mit 30° Neigung
          und Süden.
        </p>
      )}
    </>
  )
}

export function ForecastSection({ system }: { system: PvSystem }) {
  const { data: forecast, isPending, error } = useForecast(system)

  return (
    <section className="space-y-2 border-t pt-4">
      <h3 className="font-medium">
        {system.arrays.length > 0
          ? "Erwarteter Ertrag in den nächsten Tagen"
          : "Sonne in den nächsten Tagen"}
      </h3>
      {isPending && <p className="text-muted-foreground">Lade …</p>}
      {!forecast && error && (
        <p className="text-destructive">{errorMessage(error)}</p>
      )}
      {forecast && forecast.days.length === 0 && (
        <p className="text-muted-foreground">
          Für diesen Standort ist noch kein Wetter geladen. Das geschieht alle
          drei Stunden.
        </p>
      )}
      {forecast && forecast.days.length > 0 && (
        <>
          <table className="w-full">
            <thead className="sr-only">
              <tr>
                <th scope="col">Tag</th>
                <th scope="col">Anteil eines klaren Sommertags</th>
                <th scope="col">Menge</th>
                <th scope="col">Temperatur</th>
              </tr>
            </thead>
            <tbody>
              {forecast.days.map((day) => {
                const share = Math.min(
                  100,
                  Math.round(
                    100 *
                      (day.energy_kwh === null
                        ? day.irradiation_kwh_m2 / MAX_IRRADIATION
                        : day.energy_kwh / (MAX_YIELD * system.gross_power_kwp)),
                  ),
                )
                return (
                  <tr key={day.day}>
                    <td className="w-px py-1 pr-3 whitespace-nowrap">
                      {weekday.format(new Date(`${day.day}T00:00:00Z`))}
                    </td>
                    <td className="py-1" aria-label={`${share} %`}>
                      <div className="h-2 rounded-full bg-muted">
                        <div
                          className="h-2 min-w-1 rounded-full bg-amber-500"
                          style={{ width: `${share}%` }}
                        />
                      </div>
                    </td>
                    <td className="w-px py-1 pl-3 text-right whitespace-nowrap tabular-nums">
                      {amount(day)}
                    </td>
                    <td className="w-px py-1 pl-3 text-right whitespace-nowrap text-muted-foreground tabular-nums">
                      {/* + 0: no "-0" */}
                      {Math.round(day.temperature_min) + 0} bis{" "}
                      {Math.round(day.temperature_max) + 0} °C
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
          <Reliability system={system} forecast={forecast} />
          <p className="text-xs text-muted-foreground">
            Ein voller Balken entspricht einem klaren Sommertag. Wetterdaten:{" "}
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
            ), Deutscher Wetterdienst
            {forecast.updated_at &&
              `, Stand ${new Date(forecast.updated_at).toLocaleString("de-DE", { dateStyle: "short", timeStyle: "short" })}`}
          </p>
        </>
      )}
    </section>
  )
}
