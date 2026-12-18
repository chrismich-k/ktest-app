import { useState } from "react"
import { Pencil, Trash2 } from "lucide-react"
import { Button } from "@/components/ui/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import { PvSystemForm } from "@/components/pv-systems/pv-system-form"
import { errorMessage, useDeletePvSystem, type PvSystem } from "@/lib/api"
import { directionName, formatDate, formatNumber } from "@/lib/format"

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
          <Summary system={system} />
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
