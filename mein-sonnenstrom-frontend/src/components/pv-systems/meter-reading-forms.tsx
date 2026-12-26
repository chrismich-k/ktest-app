import { useId, useState, type SubmitEvent } from "react"
import { Button } from "@/components/ui/button"
import { Label } from "@/components/ui/label"
import { Field } from "@/components/pv-systems/field"
import {
  meterReadingErrorMessage,
  useAddMeterReadings,
  type Meter,
  type MeterReading,
  type MeterReadingInput,
  type PvSystem,
} from "@/lib/api"
import { formatNumber } from "@/lib/format"
import {
  checkReadings,
  formatTime,
  isBattery,
  METERS,
  meterName,
  parseEnergy,
  parseReadings,
  toLocalTime,
  toTimestamp,
} from "@/lib/meter-readings"

type Props = {
  system: PvSystem
  stored: MeterReading[]
  onDone: () => void
}

const MAX_SHOWN = 10

function Notes({ notes, problem }: { notes: string[]; problem?: boolean }) {
  if (notes.length === 0) return null
  return (
    <div
      role={problem ? "alert" : "status"}
      className={problem ? "text-destructive" : undefined}
    >
      {!problem && <p className="font-medium">Bitte prüfen:</p>}
      <ul className="list-disc space-y-1 pl-5">
        {notes.slice(0, MAX_SHOWN).map((note, index) => (
          <li key={index} className="break-words">
            {note}
          </li>
        ))}
      </ul>
      {notes.length > MAX_SHOWN && (
        <p>und {formatNumber(notes.length - MAX_SHOWN)} weitere</p>
      )}
    </div>
  )
}

// one point in time, all meters
export function MeterReadingForm({ system, stored, onDone }: Props) {
  const [at, setAt] = useState(() => toLocalTime(new Date()).slice(0, 16))
  const [values, setValues] = useState<Record<Meter, string>>({
    production: "",
    feed_in: "",
    grid_import: "",
    battery_charge: "",
    battery_discharge: "",
  })
  // only for those who have one
  const batteryMeters = METERS.filter(
    (meter) =>
      isBattery(meter) && stored.some((reading) => reading.meter === meter),
  )
  const [submitted, setSubmitted] = useState(false)
  const add = useAddMeterReadings(system.id)

  const errors: Partial<Record<Meter | "at", string>> = {}
  const readings: MeterReadingInput[] = []
  if (at === "") errors.at = "Bitte gib Datum und Uhrzeit ein."
  for (const meter of METERS) {
    if (values[meter].trim() === "") continue
    const energy = parseEnergy(values[meter])
    if (energy === null)
      errors[meter] = "Bitte gib eine Zahl ein, z. B. 12.345,6."
    else
      readings.push({
        meter,
        // some browsers leave out seconds
        read_at: at.length === 16 ? `${at}:00` : at,
        energy_kwh: Math.round(energy * 1000) / 1000,
      })
  }
  if (METERS.every((meter) => values[meter].trim() === ""))
    errors.production = "Bitte gib mindestens einen Zählerstand ein."

  const isValid = Object.keys(errors).length === 0
  const check = isValid
    ? checkReadings(stored, readings, system.gross_power_kwp)
    : { problems: [], warnings: [] }

  function submit(event: SubmitEvent) {
    event.preventDefault()
    setSubmitted(true)
    if (!isValid || check.problems.length > 0) return
    add.mutate(readings, { onSuccess: onDone })
  }

  const shown = submitted ? errors : {}
  return (
    <form
      onSubmit={submit}
      noValidate
      className="space-y-3 rounded-lg border bg-muted/40 p-3"
    >
      <div className="grid gap-4 sm:grid-cols-2">
        <Field
          label="Zeitpunkt"
          type="datetime-local"
          value={at}
          error={shown.at}
          onValue={setAt}
        />
        <Field
          label="Erzeugung (kWh)"
          value={values.production}
          error={shown.production}
          inputMode="decimal"
          autoComplete="off"
          hint="Stand des Zählers"
          onValue={(production) => setValues({ ...values, production })}
        />
        <Field
          label="Einspeisung (kWh)"
          value={values.feed_in}
          error={shown.feed_in}
          inputMode="decimal"
          autoComplete="off"
          hint="freiwillig, Stand des Zählers"
          onValue={(feed_in) => setValues({ ...values, feed_in })}
        />
        <Field
          label="Netzbezug (kWh)"
          value={values.grid_import}
          error={shown.grid_import}
          inputMode="decimal"
          autoComplete="off"
          hint="freiwillig, Stand des Zählers"
          onValue={(grid_import) => setValues({ ...values, grid_import })}
        />
        {batteryMeters.map((meter) => (
          <Field
            key={meter}
            label={`${meterName[meter]} (kWh)`}
            value={values[meter]}
            error={shown[meter]}
            inputMode="decimal"
            autoComplete="off"
            hint="freiwillig, Stand des Zählers"
            onValue={(value) => setValues({ ...values, [meter]: value })}
          />
        ))}
      </div>
      {submitted && <Notes notes={check.problems} problem />}
      <Notes notes={check.warnings} />
      {add.isError && (
        <p role="alert" className="text-destructive">
          {meterReadingErrorMessage(add.error)}
        </p>
      )}
      <div className="flex gap-2">
        <Button type="submit" size="sm" disabled={add.isPending}>
          {add.isPending ? "Speichert …" : "Speichern"}
        </Button>
        <Button type="button" variant="outline" size="sm" onClick={onDone}>
          Abbrechen
        </Button>
      </div>
    </form>
  )
}

// characters, about 3,000 lines: a text field with a year of readings every
// 15 minutes blocks the browser
const MAX_TEXT_SHOWN = 100_000

// many readings of one meter, pasted or from a text file
export function MeterReadingImport({ system, stored, onDone }: Props) {
  const id = useId()
  const [meter, setMeter] = useState<Meter>("production")
  const [text, setText] = useState("")
  const [fileError, setFileError] = useState(false)
  const add = useAddMeterReadings(system.id)

  const parsed = parseReadings(text, meter)
  const check = checkReadings(stored, parsed.readings, system.gross_power_kwp)
  const problems = [...parsed.problems, ...check.problems]
  const count = parsed.readings.length - check.unchanged
  const times = parsed.readings
    .map((reading) => toTimestamp(reading.read_at))
    .sort((a, b) => a - b)
    .map((time) => toLocalTime(new Date(time)))

  function change(value: string) {
    setText(value)
    setFileError(false)
    add.reset()
  }

  return (
    <div className="space-y-3 rounded-lg border bg-muted/40 p-3">
      <fieldset className="flex flex-wrap gap-x-4 gap-y-1">
        <legend className="mb-1 font-medium">Welcher Zähler?</legend>
        {METERS.map((value) => (
          <label key={value} className="flex items-center gap-2">
            <input
              type="radio"
              name={`${id}-meter`}
              checked={meter === value}
              onChange={() => {
                setMeter(value)
                add.reset()
              }}
            />
            {meterName[value]}
          </label>
        ))}
      </fieldset>
      <div className="space-y-1.5">
        <Label htmlFor={`${id}-file`}>Textdatei (CSV oder TSV)</Label>
        <input
          id={`${id}-file`}
          type="file"
          accept=".csv,.tsv,.txt,text/*"
          className="block w-full text-sm file:mr-3 file:h-7 file:rounded-lg file:border file:border-solid file:border-border file:bg-background file:px-2.5 file:text-sm file:font-medium"
          onChange={(event) => {
            const file = event.target.files?.[0]
            // so that the same file can be chosen again after a correction
            event.target.value = ""
            file?.text().then(change, () => setFileError(true))
          }}
        />
        {fileError && (
          <p role="alert" className="text-destructive">
            Die Datei lässt sich nicht lesen.
          </p>
        )}
      </div>
      <div className="space-y-1.5">
        {text.length > MAX_TEXT_SHOWN ? (
          <p className="text-xs text-muted-foreground">
            Der Text ist zu lang, um ihn hier anzuzeigen.
          </p>
        ) : (
          <>
            <Label htmlFor={`${id}-text`}>oder hier einfügen</Label>
            <textarea
              id={`${id}-text`}
              value={text}
              rows={8}
              spellCheck={false}
              aria-describedby={`${id}-hint`}
              placeholder={"01.10.2026\t10:53\t12.345,6"}
              className="w-full rounded-lg border border-input bg-background px-2.5 py-1 font-mono text-base outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50 md:text-sm"
              onChange={(event) => change(event.target.value)}
            />
            <p id={`${id}-hint`} className="text-xs text-muted-foreground">
              Je Zeile Datum, Uhrzeit (freiwillig) und Zählerstand in kWh. Ohne
              Uhrzeit gilt 0 Uhr. Auch die CSV-Dateien aus „Deine Daten“
              passen.
            </p>
          </>
        )}
      </div>
      <Notes notes={problems} problem />
      <Notes notes={check.warnings} />
      {parsed.readings.length > 0 && (
        <p>
          {formatNumber(parsed.readings.length)} Zählerstände erkannt (
          {formatTime(times[0])} bis {formatTime(times[times.length - 1])})
          {check.unchanged > 0 &&
            `, davon ${formatNumber(check.unchanged)} schon gespeichert`}
          .
        </p>
      )}
      {add.isError && (
        <p role="alert" className="text-destructive">
          {meterReadingErrorMessage(add.error)}
        </p>
      )}
      <div className="flex gap-2">
        <Button
          size="sm"
          disabled={add.isPending || problems.length > 0 || count === 0}
          onClick={() => add.mutate(parsed.readings, { onSuccess: onDone })}
        >
          {add.isPending ? "Speichert …" : "Importieren"}
        </Button>
        <Button variant="outline" size="sm" onClick={onDone}>
          Abbrechen
        </Button>
      </div>
    </div>
  )
}
