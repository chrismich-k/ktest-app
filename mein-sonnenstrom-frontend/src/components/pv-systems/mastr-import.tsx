import { useState, type KeyboardEvent } from "react"
import { Search } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Field } from "@/components/pv-systems/field"
import {
  mastrErrorMessage,
  useLookUpMastrUnit,
  type MastrUnit,
} from "@/lib/api"
import { formatDate, formatNumber } from "@/lib/format"
import { describeArea, parseMastrNumber, unusualStatus } from "@/lib/mastr"

function Preview({ unit }: { unit: MastrUnit }) {
  const status = unusualStatus(unit)
  const facts = [
    ["Modulleistung", `${formatNumber(unit.gross_power_kwp)} kWp`],
    [
      "Wechselrichter",
      unit.inverter_power_kw !== null &&
        `${formatNumber(unit.inverter_power_kw)} kW`,
    ],
    ["Module", unit.module_count !== null && formatNumber(unit.module_count)],
    ["Postleitzahl", unit.postal_code],
    ["Inbetriebnahme", unit.commissioned_on && formatDate(unit.commissioned_on)],
    ["Ausrichtung", unit.areas.map(describeArea).join(" / ")],
    ["Status", status],
  ].filter(([, value]) => value)
  return (
    <dl className="grid gap-2 text-sm sm:grid-cols-2">
      {facts.map(([label, value]) => (
        <div key={String(label)}>
          <dt className="text-muted-foreground">{label}</dt>
          <dd>{value}</dd>
        </div>
      ))}
    </dl>
  )
}

// Looks up a unit and offers its data to the form. Lies inside the form,
// so nothing here may submit it.
export function MastrImport({
  usedNumbers,
  canLink,
  onAdd,
  onLink,
}: {
  usedNumbers: string[]
  canLink: boolean // there are filled arrays without a unit
  onAdd: (unit: MastrUnit) => void
  onLink: (unit: MastrUnit) => void
}) {
  const [input, setInput] = useState("")
  const [inputError, setInputError] = useState<string>()
  const lookUp = useLookUpMastrUnit()
  const unit = lookUp.data

  function search() {
    const number = parseMastrNumber(input)
    if (number === null)
      setInputError("Die Nummer besteht aus SEE und zwölf Ziffern.")
    else if (usedNumbers.includes(number))
      setInputError("Diese Nummer ist hier schon übernommen.")
    else lookUp.mutate(number)
  }

  function change(value: string) {
    setInput(value)
    setInputError(undefined)
    lookUp.reset()
  }

  function use(action: (unit: MastrUnit) => void) {
    if (unit) action(unit)
    change("")
  }

  return (
    <section className="space-y-3 rounded-lg border bg-muted/40 p-3">
      <div>
        <h3 className="font-medium">Aus dem Marktstammdatenregister</h3>
        <p className="text-sm text-muted-foreground">
          Freiwillig: Übernimm die Daten, mit denen deine Anlage dort
          registriert ist. Du kannst danach alles ändern.
        </p>
      </div>
      <div className="flex flex-wrap items-start gap-2">
        <div className="min-w-0 flex-1 basis-56">
          <Field
            label="MaStR-Nummer der Einheit"
            value={input}
            error={inputError}
            hint="beginnt mit SEE, nicht mit EEG oder ABR"
            placeholder="SEE…"
            maxLength={30}
            autoCapitalize="characters"
            autoComplete="off"
            onValue={change}
            onKeyDown={(event: KeyboardEvent) => {
              if (event.key !== "Enter") return
              event.preventDefault()
              if (!lookUp.isPending) search()
            }}
          />
        </div>
        <Button
          type="button"
          variant="outline"
          className="mt-5"
          disabled={lookUp.isPending}
          onClick={search}
        >
          <Search aria-hidden="true" />
          {lookUp.isPending ? "Sucht …" : "Daten abrufen"}
        </Button>
      </div>
      {lookUp.isError && (
        <p role="alert" className="text-sm text-destructive">
          {mastrErrorMessage(lookUp.error)}
        </p>
      )}
      {unit && (
        <div className="space-y-3 border-t pt-3">
          <Preview unit={unit} />
          <div className="flex flex-wrap gap-2">
            {canLink && (
              <Button type="button" size="sm" onClick={() => use(onLink)}>
                Mit meinen Teilflächen verknüpfen
              </Button>
            )}
            <Button
              type="button"
              size="sm"
              variant={canLink ? "outline" : "default"}
              onClick={() => use(onAdd)}
            >
              {canLink ? "Als neue Teilflächen hinzufügen" : "Übernehmen"}
            </Button>
          </div>
          <p className="text-xs text-muted-foreground">
            {canLink &&
              "Verknüpfen ändert deine Teilflächen nicht, sondern zeigt dir Abweichungen. "}
            Bereits ausgefüllte Felder bleiben unverändert.
          </p>
        </div>
      )}
    </section>
  )
}
