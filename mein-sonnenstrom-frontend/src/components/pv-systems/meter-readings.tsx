import { useState } from "react"
import { FileUp, Plus, Router, Trash2 } from "lucide-react"
import { Button } from "@/components/ui/button"
import { DeviceAccess } from "@/components/pv-systems/device-access"
import {
  MeterReadingForm,
  MeterReadingImport,
} from "@/components/pv-systems/meter-reading-forms"
import {
  errorMessage,
  meterReadingErrorMessage,
  useDeleteMeterReading,
  useMeterReadings,
  type PvSystem,
} from "@/lib/api"
import { formatNumber } from "@/lib/format"
import {
  formatTime,
  isBattery,
  METERS,
  meterName,
  readingRows,
  type ReadingRow,
} from "@/lib/meter-readings"

const SHOWN = 8

// differences of decimal numbers carry rounding errors
const formatEnergy = (energy: number) =>
  formatNumber(Math.round(energy * 10) / 10)

function State({ state }: { state: ReadingRow["production"] }) {
  if (!state) return "–"
  return (
    <>
      {formatNumber(state.reading.energy_kwh)}
      {state.energy !== null && (
        <span className="block text-xs text-muted-foreground">
          +{formatEnergy(state.energy)}
        </span>
      )}
    </>
  )
}

function SelfConsumption({ value }: { value: ReadingRow["selfConsumption"] }) {
  if (!value) return "–"
  // a little less than zero: the meters were not read in the same second
  if (value.energy < -0.5)
    return (
      <span className="text-xs text-destructive">
        mehr eingespeist als erzeugt
      </span>
    )
  return (
    <>
      {formatEnergy(Math.max(0, value.energy))}
      {value.share !== null && (
        <span className="block text-xs text-muted-foreground">
          {Math.round(Math.max(0, value.share) * 100)} %
        </span>
      )}
    </>
  )
}

function DeleteRow({
  systemId,
  row,
  onDone,
}: {
  systemId: string
  row: ReadingRow
  onDone: () => void
}) {
  const remove = useDeleteMeterReading(systemId)
  return (
    <tr>
      <td colSpan={9} className="py-2">
        <div className="flex flex-wrap items-center gap-2">
          <span>{formatTime(row.at)} endgültig löschen:</span>
          {METERS.map((meter) => {
            const state = row[meter]
            return (
              state && (
                <Button
                  key={meter}
                  variant="destructive"
                  size="sm"
                  disabled={remove.isPending}
                  onClick={() =>
                    remove.mutate(state.reading.id, { onSuccess: onDone })
                  }
                >
                  {meterName[meter]} {formatNumber(state.reading.energy_kwh)}
                </Button>
              )
            )
          })}
          <Button variant="outline" size="sm" onClick={onDone}>
            Abbrechen
          </Button>
          {remove.isError && (
            <p role="alert" className="w-full text-destructive">
              {meterReadingErrorMessage(remove.error)}
            </p>
          )}
        </div>
      </td>
    </tr>
  )
}

function ReadingTable({
  systemId,
  rows,
}: {
  systemId: string
  rows: ReadingRow[]
}) {
  const [all, setAll] = useState(false)
  const [deleting, setDeleting] = useState<string>()
  // two more columns only for those who have this meter
  const hasImport = rows.some((row) => row.grid_import)
  const hasBattery = rows.some((row) =>
    METERS.some((meter) => isBattery(meter) && row[meter]),
  )
  const newestFirst = rows.toReversed()
  const shown = all ? newestFirst : newestFirst.slice(0, SHOWN)
  const heading = "py-1 pl-1.5 text-right align-bottom font-normal sm:pl-3"
  const cell = "py-2 pl-1.5 text-right align-top tabular-nums sm:pl-3"
  return (
    <>
      <div className="relative overflow-x-auto">
        <table className="w-full text-xs sm:text-sm">
          <thead className="text-muted-foreground">
            <tr>
              <th scope="col" className="py-1 text-left align-bottom font-normal">
                Zeitpunkt
              </th>
              <th scope="col" className={heading}>
                Erzeugung
              </th>
              <th scope="col" className={heading}>
                Einspeisung
              </th>
              <th scope="col" className={heading}>
                Eigen&shy;verbrauch
              </th>
              {hasBattery && (
                <>
                  <th scope="col" className={heading}>
                    Akku ge&shy;laden
                  </th>
                  <th scope="col" className={heading}>
                    Akku ent&shy;laden
                  </th>
                </>
              )}
              {hasImport && (
                <>
                  <th scope="col" className={heading}>
                    Netz&shy;bezug
                  </th>
                  <th scope="col" className={heading}>
                    Verbrauch
                  </th>
                </>
              )}
              <th>
                <span className="sr-only">Löschen</span>
              </th>
            </tr>
          </thead>
          <tbody className="divide-y border-t">
            {shown.map((row) => {
              const key = METERS.map((meter) => row[meter]).find(Boolean)!
                .reading.id
              return deleting === key ? (
                <DeleteRow
                  key={key}
                  systemId={systemId}
                  row={row}
                  onDone={() => setDeleting(undefined)}
                />
              ) : (
                <tr key={key}>
                  <td className="py-2 align-top">{formatTime(row.at)}</td>
                  <td className={cell}>
                    <State state={row.production} />
                  </td>
                  <td className={cell}>
                    <State state={row.feed_in} />
                  </td>
                  <td className={cell}>
                    <SelfConsumption value={row.selfConsumption} />
                  </td>
                  {hasBattery && (
                    <>
                      <td className={cell}>
                        <State state={row.battery_charge} />
                      </td>
                      <td className={cell}>
                        <State state={row.battery_discharge} />
                      </td>
                    </>
                  )}
                  {hasImport && (
                    <>
                      <td className={cell}>
                        <State state={row.grid_import} />
                      </td>
                      <td className={cell}>
                        {row.consumption === null
                          ? "–"
                          : formatEnergy(Math.max(0, row.consumption))}
                      </td>
                    </>
                  )}
                  <td className="py-1 text-right align-top sm:pl-1">
                    <Button
                      variant="ghost"
                      size="icon-sm"
                      aria-label={`Zählerstand vom ${formatTime(row.at)} löschen`}
                      onClick={() => setDeleting(key)}
                    >
                      <Trash2 aria-hidden="true" />
                    </Button>
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
      <p className="text-xs text-muted-foreground">
        Alle Werte in kWh, darunter jeweils der Zuwachs seit der vorigen
        Ablesung. Eigenverbrauch ist, was seit der letzten gemeinsamen Ablesung
        von Erzeugung und Einspeisung erzeugt, aber nicht eingespeist wurde.
        {hasBattery &&
          " Was in den Akku ging, zählt erst, wenn es wieder herauskommt."}
        {hasImport &&
          " Verbrauch ist Eigenverbrauch und Netzbezug zusammen, seit der letzten Ablesung aller Zähler."}{" "}
        An Tagen mit vielen Ablesungen steht hier nur die erste.
      </p>
      {rows.length > SHOWN && (
        <Button variant="ghost" size="sm" onClick={() => setAll(!all)}>
          {all ? "Weniger anzeigen" : `Alle ${formatNumber(rows.length)} anzeigen`}
        </Button>
      )}
    </>
  )
}

export function MeterReadings({ system }: { system: PvSystem }) {
  const { data: readings, isPending, error } = useMeterReadings(system.id)
  const [mode, setMode] = useState<"view" | "add" | "import" | "device">(
    "view",
  )
  const view = () => setMode("view")

  return (
    <section className="space-y-3 border-t pt-4">
      <h3 className="font-medium">Zählerstände</h3>
      {isPending && <p className="text-muted-foreground">Lade …</p>}
      {!readings && error && (
        <p className="text-destructive">{errorMessage(error)}</p>
      )}
      {readings && (
        <>
          {mode === "view" && (
            <div className="flex flex-wrap gap-2">
              <Button variant="outline" size="sm" onClick={() => setMode("add")}>
                <Plus aria-hidden="true" /> Eintragen
              </Button>
              <Button
                variant="outline"
                size="sm"
                onClick={() => setMode("import")}
              >
                <FileUp aria-hidden="true" /> Importieren
              </Button>
              <Button
                variant="outline"
                size="sm"
                onClick={() => setMode("device")}
              >
                <Router aria-hidden="true" /> Geräte anbinden
              </Button>
            </div>
          )}
          {mode === "add" && (
            <MeterReadingForm system={system} stored={readings} onDone={view} />
          )}
          {mode === "device" && (
            <DeviceAccess systemId={system.id} onDone={view} />
          )}
          {mode === "import" && (
            <MeterReadingImport
              system={system}
              stored={readings}
              onDone={view}
            />
          )}
          {readings.length === 0 ? (
            <p className="text-muted-foreground">
              Noch keine. Mit den Ständen deines Erzeugungszählers lässt sich
              später prüfen, wie gut eine Ertragsvorhersage zu deiner Anlage
              passt.
            </p>
          ) : (
            <ReadingTable systemId={system.id} rows={readingRows(readings)} />
          )}
        </>
      )}
    </section>
  )
}
