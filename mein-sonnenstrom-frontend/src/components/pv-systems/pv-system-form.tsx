import { useState, type SubmitEvent } from "react"
import { Plus, Trash2, Unlink } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Field } from "@/components/pv-systems/field"
import { MastrImport } from "@/components/pv-systems/mastr-import"
import {
  addUnit,
  canLink,
  linkUnit,
  newArray,
  toValues,
  validate,
  type ArrayValues,
  type Errors,
  type SystemValues,
} from "@/components/pv-systems/form-values"
import {
  errorMessage,
  useSavePvSystem,
  type MastrUnit,
  type PvSystem,
} from "@/lib/api"
import { directionName, formatNumber, parseNumber } from "@/lib/format"
import { describeArea } from "@/lib/mastr"

const MAX_ARRAYS = 20 // as in the API

function azimuthHint(input: string) {
  const azimuth = parseNumber(input)
  return azimuth !== null && azimuth <= 360
    ? `entspricht etwa ${directionName(azimuth)}`
    : "90 = Ost, 180 = Süd, 270 = West"
}

// what the MaStR says about an array: only ranges, and one power for all
// arrays of the unit
function MastrNote({ unit }: { unit: MastrUnit }) {
  return (
    <p className="text-xs text-muted-foreground">
      Laut MaStR ({unit.mastr_number}): {unit.areas.map(describeArea).join(" / ")};{" "}
      {unit.areas.length > 1 && "zusammen "}
      {formatNumber(unit.gross_power_kwp)} kWp. Das MaStR kennt Ausrichtung und
      Neigung nur ungefähr, trage hier möglichst die genauen Werte ein.
    </p>
  )
}

// creates a PV system, or edits the given one
export function PvSystemForm({
  system,
  onDone,
}: {
  system?: PvSystem
  onDone: () => void
}) {
  const [values, setValues] = useState(() => toValues(system))
  // errors show up after the first try to save and then follow the input
  const [submitted, setSubmitted] = useState(false)
  const save = useSavePvSystem(system?.id)
  const [units, setUnits] = useState<MastrUnit[]>(system?.mastr_units ?? [])

  const result = validate(values)
  const errors: Errors = submitted && "errors" in result ? result.errors : {}

  const set = (change: Partial<SystemValues>) =>
    setValues((current) => ({ ...current, ...change }))

  const setArray = (key: string, change: Partial<ArrayValues>) =>
    setValues((current) => ({
      ...current,
      arrays: current.arrays.map((array) =>
        array.key === key ? { ...array, ...change } : array,
      ),
    }))

  function take(
    unit: MastrUnit,
    change: (values: SystemValues, unit: MastrUnit) => SystemValues,
  ) {
    setUnits((current) => [
      ...current.filter((u) => u.mastr_number !== unit.mastr_number),
      unit,
    ])
    setValues((current) => change(current, unit))
  }

  function submit(event: SubmitEvent) {
    event.preventDefault()
    setSubmitted(true)
    if ("errors" in result) return
    save.mutate(result.input, { onSuccess: onDone })
  }

  return (
    <form onSubmit={submit} noValidate className="space-y-6">
      <MastrImport
        usedNumbers={values.arrays.flatMap((array) => array.mastrNumber ?? [])}
        canLink={values.arrays.some(canLink)}
        onAdd={(unit) => take(unit, addUnit)}
        onLink={(unit) => take(unit, linkUnit)}
      />
      <div className="grid gap-4 sm:grid-cols-2">
        <Field
          label="Name der Anlage"
          value={values.name}
          error={errors.name}
          maxLength={100}
          placeholder="z. B. Zuhause"
          onValue={(name) => set({ name })}
        />
        <Field
          label="Postleitzahl"
          value={values.postalCode}
          error={errors.postalCode}
          inputMode="numeric"
          maxLength={5}
          onValue={(postalCode) => set({ postalCode })}
        />
        <Field
          label="Inbetriebnahme"
          type="date"
          value={values.commissionedOn}
          error={errors.commissionedOn}
          onValue={(commissionedOn) => set({ commissionedOn })}
        />
        <Field
          label="Wechselrichterleistung (kW)"
          value={values.inverterPower}
          error={errors.inverterPower}
          inputMode="decimal"
          hint="bei mehreren Wechselrichtern die Summe"
          onValue={(inverterPower) => set({ inverterPower })}
        />
      </div>

      <section className="space-y-3">
        <div>
          <h3 className="font-medium">Teilflächen</h3>
          <p className="text-sm text-muted-foreground">
            Module mit gleicher Neigung und Ausrichtung bilden eine Teilfläche.
            Ein Ost-West-Dach hat zum Beispiel zwei.
          </p>
        </div>
        {values.arrays.map((array, index) => {
          const error = (field: string) => errors[`arrays.${array.key}.${field}`]
          const unit = units.find((u) => u.mastr_number === array.mastrNumber)
          return (
            <fieldset key={array.key} className="rounded-lg border p-3">
              <legend className="px-1 text-sm text-muted-foreground">
                Teilfläche {index + 1}
              </legend>
              <div className="grid gap-4 sm:grid-cols-2">
                <Field
                  label="Name"
                  value={array.name}
                  error={error("name")}
                  maxLength={100}
                  onValue={(name) => setArray(array.key, { name })}
                />
                <Field
                  label="Modulleistung (kWp)"
                  value={array.peakPower}
                  error={error("peakPower")}
                  inputMode="decimal"
                  hint="Summe aller Module dieser Fläche"
                  onValue={(peakPower) => setArray(array.key, { peakPower })}
                />
                <Field
                  label="Neigung (Grad)"
                  value={array.tilt}
                  error={error("tilt")}
                  inputMode="decimal"
                  hint="0 = waagerecht, 90 = senkrecht"
                  onValue={(tilt) => setArray(array.key, { tilt })}
                />
                <Field
                  label="Ausrichtung (Grad)"
                  value={array.azimuth}
                  error={error("azimuth")}
                  inputMode="decimal"
                  hint={azimuthHint(array.azimuth)}
                  onValue={(azimuth) => setArray(array.key, { azimuth })}
                />
              </div>
              {unit && (
                <div className="mt-3">
                  <MastrNote unit={unit} />
                </div>
              )}
              <div className="mt-3 flex flex-wrap gap-2">
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  onClick={() =>
                    set({
                      arrays: values.arrays.filter((a) => a.key !== array.key),
                    })
                  }
                >
                  <Trash2 aria-hidden="true" /> Teilfläche entfernen
                </Button>
                {array.mastrNumber && (
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    onClick={() => setArray(array.key, { mastrNumber: null })}
                  >
                    <Unlink aria-hidden="true" /> MaStR-Verknüpfung lösen
                  </Button>
                )}
              </div>
            </fieldset>
          )
        })}
        <Button
          type="button"
          variant="outline"
          size="sm"
          disabled={values.arrays.length >= MAX_ARRAYS}
          onClick={() =>
            set({
              arrays: [
                ...values.arrays,
                newArray(`Teilfläche ${values.arrays.length + 1}`),
              ],
            })
          }
        >
          <Plus aria-hidden="true" /> Teilfläche hinzufügen
        </Button>
      </section>

      {Object.keys(errors).length > 0 && (
        <p role="alert" className="text-sm text-destructive">
          Bitte prüfe die markierten Felder.
        </p>
      )}
      {save.isError && (
        <p role="alert" className="text-sm text-destructive">
          {errorMessage(save.error)}
        </p>
      )}
      <div className="flex gap-2">
        <Button type="submit" disabled={save.isPending}>
          {save.isPending ? "Speichert …" : "Speichern"}
        </Button>
        <Button type="button" variant="outline" onClick={onDone}>
          Abbrechen
        </Button>
      </div>
    </form>
  )
}
