import { useState } from "react"
import { Pencil, RefreshCw, Trash2 } from "lucide-react"
import { Button } from "@/components/ui/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import { ComparisonSection } from "@/components/pv-systems/comparison-section"
import { ForecastSection } from "@/components/pv-systems/forecast-section"
import { MeterReadings } from "@/components/pv-systems/meter-readings"
import { PriceSection } from "@/components/pv-systems/price-section"
import { PvSystemForm } from "@/components/pv-systems/pv-system-form"
import {
  errorMessage,
  mastrErrorMessage,
  useDeletePvSystem,
  useLookUpMastrUnit,
  type MastrUnit,
  type PvSystem,
} from "@/lib/api"
import {
  directionName,
  formatCoordinates,
  formatDate,
  formatNumber,
} from "@/lib/format"
import { differences, unusualStatus } from "@/lib/mastr"

function MastrUnitLine({ unit }: { unit: MastrUnit }) {
  const lookUp = useLookUpMastrUnit()
  const status = unusualStatus(unit)
  return (
    <li>
      <div className="flex flex-wrap items-center gap-x-3">
        <span>{unit.mastr_number}</span>
        {status && <span>{status}</span>}
        <span className="text-muted-foreground">
          abgerufen am {new Date(unit.fetched_at).toLocaleDateString("de-DE")}
        </span>
        <Button
          variant="ghost"
          size="sm"
          disabled={lookUp.isPending}
          onClick={() => lookUp.mutate(unit.mastr_number)}
        >
          <RefreshCw aria-hidden="true" />
          {lookUp.isPending ? "Fragt ab …" : "Aktualisieren"}
        </Button>
      </div>
      {lookUp.isError && (
        <p role="alert" className="text-destructive">
          {mastrErrorMessage(lookUp.error)}
        </p>
      )}
    </li>
  )
}

function MastrComparison({ system }: { system: PvSystem }) {
  const found = differences(system)
  return (
    <section className="space-y-2 border-t pt-4">
      <h3 className="font-medium">Marktstammdatenregister</h3>
      <ul>
        {system.mastr_units.map((unit) => (
          <MastrUnitLine key={unit.mastr_number} unit={unit} />
        ))}
      </ul>
      {found.length === 0 ? (
        <p className="text-muted-foreground">
          Deine Angaben passen zu den registrierten Daten.
        </p>
      ) : (
        <>
          <p>Abweichungen (es gelten deine Angaben):</p>
          <ul className="list-disc space-y-1 pl-5">
            {found.map((difference) => (
              <li key={difference} className="break-words">
                {difference}
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  )
}

function LocationLine({ system }: { system: PvSystem }) {
  const { location } = system
  if (!location)
    return (
      <p>
        Standort unbekannt. Für das Wetter braucht deine Anlage eine
        Postleitzahl oder Koordinaten.
      </p>
    )
  return (
    <div>
      <p className="break-words">
        <span className="text-muted-foreground">Standort für das Wetter: </span>
        {location.municipality ?? "eigene Koordinaten"} (
        {formatCoordinates(location.latitude, location.longitude)})
      </p>
      {location.is_assumed && (
        <p>
          Zu deiner Postleitzahl gehören mehrere Gemeinden. Bitte wähle deine
          unter „Bearbeiten“ aus.
        </p>
      )}
    </div>
  )
}

function Summary({ system }: { system: PvSystem }) {
  const facts = [
    ["Modulleistung (brutto)", `${formatNumber(system.gross_power_kwp)} kWp`],
    [
      "Wechselrichter",
      system.inverter_power_kw === null
        ? "–"
        : `${formatNumber(system.inverter_power_kw)} kW`,
    ],
    [
      "Nettonennleistung",
      system.net_power_kw === null
        ? "–"
        : `${formatNumber(system.net_power_kw)} kW`,
    ],
  ]
  return (
    <div className="space-y-4">
      <dl className="grid gap-3 sm:grid-cols-3">
        {facts.map(([label, value]) => (
          <div key={label}>
            <dt className="text-muted-foreground">{label}</dt>
            <dd className="text-base font-medium">{value}</dd>
          </div>
        ))}
      </dl>
      <LocationLine system={system} />
      <ul className="divide-y border-t">
        {system.arrays.map((array) => (
          <li key={array.id} className="flex flex-wrap gap-x-4 py-2">
            <span className="font-medium break-words">{array.name}</span>
            <span>{formatNumber(array.peak_power_kwp)} kWp</span>
            {array.tilt_deg !== null && (
              <span>{formatNumber(array.tilt_deg)}° Neigung</span>
            )}
            {array.azimuth_deg !== null && (
              <span>
                {directionName(array.azimuth_deg)} (
                {formatNumber(array.azimuth_deg)}°)
              </span>
            )}
          </li>
        ))}
      </ul>
      {system.mastr_units.length > 0 && <MastrComparison system={system} />}
    </div>
  )
}

export function PvSystemCard({ system }: { system: PvSystem }) {
  const [mode, setMode] = useState<"view" | "edit" | "delete">("view")
  const remove = useDeletePvSystem(system.id)
  const view = () => setMode("view")

  const details = [
    system.postal_code,
    system.commissioned_on &&
      `in Betrieb seit ${formatDate(system.commissioned_on)}`,
  ].filter(Boolean)

  return (
    <Card>
      <CardHeader>
        <CardTitle className="break-words">{system.name}</CardTitle>
        {details.length > 0 && (
          <CardDescription>{details.join(", ")}</CardDescription>
        )}
      </CardHeader>
      <CardContent>
        {mode === "edit" ? (
          <PvSystemForm system={system} onDone={view} />
        ) : (
          <div className="space-y-4">
            <Summary system={system} />
            {system.location && <ForecastSection system={system} />}
            <MeterReadings system={system} />
            <PriceSection systemId={system.id} kind="electricity-prices" />
            <PriceSection
              systemId={system.id}
              kind="feed-in-tariffs"
              commissionedOn={system.commissioned_on ?? undefined}
            />
            <ComparisonSection system={system} />
          </div>
        )}
      </CardContent>
      {mode === "view" && (
        <CardFooter className="gap-2">
          <Button variant="outline" size="sm" onClick={() => setMode("edit")}>
            <Pencil aria-hidden="true" /> Bearbeiten
          </Button>
          <Button variant="ghost" size="sm" onClick={() => setMode("delete")}>
            <Trash2 aria-hidden="true" /> Löschen
          </Button>
        </CardFooter>
      )}
      {mode === "delete" && (
        <CardFooter className="flex-wrap gap-2">
          <span className="mr-auto">Diese Anlage endgültig löschen?</span>
          <Button
            variant="destructive"
            size="sm"
            disabled={remove.isPending}
            onClick={() => remove.mutate()}
          >
            Endgültig löschen
          </Button>
          <Button variant="outline" size="sm" onClick={view}>
            Abbrechen
          </Button>
          {remove.isError && (
            <p role="alert" className="w-full text-destructive">
              {errorMessage(remove.error)}
            </p>
          )}
        </CardFooter>
      )}
    </Card>
  )
}
