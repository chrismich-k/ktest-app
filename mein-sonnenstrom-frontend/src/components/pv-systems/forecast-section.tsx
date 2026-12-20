import { errorMessage, useForecast, type PvSystem } from "@/lib/api"
import { formatNumber } from "@/lib/format"

const weekday = new Intl.DateTimeFormat("de-DE", {
  weekday: "short",
  day: "2-digit",
  month: "2-digit",
  timeZone: "UTC",
})

// as much as the clearest summer days bring: the bars show the season, too
const MAX_IRRADIATION = 8.5 // kWh per square metre and day

export function ForecastSection({ system }: { system: PvSystem }) {
  const { data: forecast, isPending, error } = useForecast(system)

  return (
    <section className="space-y-2 border-t pt-4">
      <h3 className="font-medium">Sonne in den nächsten Tagen</h3>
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
                <th scope="col">Einstrahlung</th>
                <th scope="col">Temperatur</th>
              </tr>
            </thead>
            <tbody>
              {forecast.days.map((day) => {
                const share = Math.min(
                  100,
                  Math.round((day.irradiation_kwh_m2 / MAX_IRRADIATION) * 100),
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
                      {formatNumber(
                        Math.round(day.irradiation_kwh_m2 * 10) / 10,
                      )}{" "}
                      kWh/m²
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
          <p className="text-xs text-muted-foreground">
            Einstrahlung auf eine waagerechte Fläche; ein klarer Sommertag
            bringt etwa {formatNumber(MAX_IRRADIATION)} kWh/m². Wetterdaten:{" "}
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
