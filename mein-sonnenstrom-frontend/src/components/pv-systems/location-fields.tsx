import { useId } from "react"
import { Field } from "@/components/pv-systems/field"
import { type Errors, type SystemValues } from "@/components/pv-systems/form-values"
import { Label } from "@/components/ui/label"
import { useMunicipalities, type Municipality } from "@/lib/api"
import { formatCoordinates, parseCoordinates } from "@/lib/format"

// a few postcodes cover two municipalities of the same name
const label = (entry: Municipality, all: Municipality[]) =>
  all.filter((other) => other.municipality === entry.municipality).length > 1
    ? `${entry.municipality} (${entry.municipality_key})`
    : entry.municipality

export function LocationFields({
  values,
  errors,
  onChange,
}: {
  values: SystemValues
  errors: Errors
  onChange: (change: Partial<SystemValues>) => void
}) {
  const id = useId()
  const { data: municipalities } = useMunicipalities(values.postalCode.trim())
  const coordinates = parseCoordinates(values.coordinates)

  return (
    <section className="space-y-3">
      <div>
        <h3 className="font-medium">Standort</h3>
        <p className="text-sm text-muted-foreground">
          Damit finden wir das passende Wetter. Die Postleitzahl genügt.
        </p>
      </div>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field
          label="Postleitzahl"
          value={values.postalCode}
          error={errors.postalCode}
          hint={
            municipalities?.length === 1
              ? municipalities[0].municipality
              : municipalities?.length === 0
                ? "Zu dieser Postleitzahl kennen wir keinen Ort."
                : undefined
          }
          inputMode="numeric"
          maxLength={5}
          // the municipality belongs to the old postcode
          onValue={(postalCode) => onChange({ postalCode, municipalityKey: "" })}
        />
        {municipalities && municipalities.length > 1 && (
          <div className="space-y-1.5">
            <Label htmlFor={`${id}-municipality`}>Gemeinde</Label>
            <select
              id={`${id}-municipality`}
              value={values.municipalityKey}
              className="h-8 w-full min-w-0 rounded-lg border border-input bg-background px-2 text-base outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50 md:text-sm"
              onChange={(event) =>
                onChange({ municipalityKey: event.target.value })
              }
            >
              <option value="">Bitte wählen</option>
              {municipalities
                .toSorted((a, b) =>
                  a.municipality.localeCompare(b.municipality, "de"),
                )
                .map((entry) => (
                  <option
                    key={entry.municipality_key}
                    value={entry.municipality_key}
                  >
                    {label(entry, municipalities)}
                  </option>
                ))}
            </select>
          </div>
        )}
        <div className="sm:col-span-2">
          <Field
            label="Eigene Koordinaten (freiwillig)"
            value={values.coordinates}
            error={errors.coordinates}
            autoComplete="off"
            placeholder="50,94 / 6,96"
            hint={
              coordinates
                ? `Gespeichert wird ${formatCoordinates(coordinates.latitude, coordinates.longitude)}, auf etwa 1 km gerundet.`
                : "Nur nötig, wenn deine Anlage weit von der Ortsmitte entfernt ist. Wir runden auf etwa 1 km."
            }
            onValue={(value) => onChange({ coordinates: value })}
          />
        </div>
      </div>
      <p className="text-xs text-muted-foreground">
        Ortsdaten: ©{" "}
        <a
          href="https://www.openstreetmap.org/copyright"
          target="_blank"
          rel="noreferrer"
          className="underline"
        >
          OpenStreetMap-Mitwirkende
        </a>{" "}
        (ODbL), ©{" "}
        <a
          href="https://www.bkg.bund.de"
          target="_blank"
          rel="noreferrer"
          className="underline"
        >
          BKG
        </a>{" "}
        (2026){" "}
        <a
          href="https://creativecommons.org/licenses/by/4.0/"
          target="_blank"
          rel="noreferrer"
          className="underline"
        >
          CC BY 4.0
        </a>
        , Daten verändert
      </p>
    </section>
  )
}
