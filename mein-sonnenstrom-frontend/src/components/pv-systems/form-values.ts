import type { PvSystem, PvSystemInput } from "@/lib/api"
import { parseNumber } from "@/lib/format"

// the form as typed; numbers are parsed on submit
export type ArrayValues = {
  key: string // React key, also for arrays not saved yet
  id?: string
  name: string
  peakPower: string
  tilt: string
  azimuth: string
}

export type SystemValues = {
  name: string
  postalCode: string
  commissionedOn: string
  inverterPower: string
  arrays: ArrayValues[]
}

// message per field: "name", "arrays.<key>.tilt", ...
export type Errors = Record<string, string>

const text = (value: number | null) =>
  value === null ? "" : String(value).replace(".", ",")

export const newArray = (name: string): ArrayValues => ({
  key: crypto.randomUUID(),
  name,
  peakPower: "",
  tilt: "",
  azimuth: "",
})

export const toValues = (system?: PvSystem): SystemValues => ({
  name: system?.name ?? "",
  postalCode: system?.postal_code ?? "",
  commissionedOn: system?.commissioned_on ?? "",
  inverterPower: text(system?.inverter_power_kw ?? null),
  arrays: system?.arrays.map((array) => ({
    key: array.id,
    id: array.id,
    name: array.name,
    peakPower: text(array.peak_power_kwp),
    tilt: text(array.tilt_deg),
    azimuth: text(array.azimuth_deg),
  })) ?? [newArray("Dach")],
})

// the API's limits (mein-sonnenstrom-api, pv_systems.py)
export function validate(
  values: SystemValues,
): { input: PvSystemInput } | { errors: Errors } {
  const errors: Errors = {}

  function name(field: string, value: string) {
    const trimmed = value.trim()
    if (trimmed === "") errors[field] = "Bitte gib einen Namen ein."
    return trimmed
  }

  function number(
    field: string,
    value: string,
    min: number,
    max: number,
    unit: string,
  ) {
    if (value.trim() === "") return null
    const parsed = parseNumber(value)
    if (parsed === null) errors[field] = "Bitte gib eine Zahl ein, z. B. 9,9."
    else if (parsed < min || parsed > max)
      errors[field] = `Erlaubt sind ${text(min)} bis ${max.toLocaleString("de-DE")} ${unit}.`
    return parsed
  }

  const postalCode = values.postalCode.trim()
  if (postalCode !== "" && !/^[0-9]{5}$/.test(postalCode))
    errors.postalCode = "Die Postleitzahl hat fünf Ziffern."

  const input: PvSystemInput = {
    name: name("name", values.name),
    postal_code: postalCode || null,
    commissioned_on: values.commissionedOn || null,
    inverter_power_kw: number(
      "inverterPower",
      values.inverterPower,
      0.001,
      1_000_000,
      "kW",
    ),
    arrays: values.arrays.map((array) => {
      const field = `arrays.${array.key}`
      const peakPower = number(
        `${field}.peakPower`,
        array.peakPower,
        0.001,
        1_000_000,
        "kWp",
      )
      if (peakPower === null)
        errors[`${field}.peakPower`] ??= "Bitte gib die Modulleistung ein."
      return {
        id: array.id,
        name: name(`${field}.name`, array.name),
        peak_power_kwp: peakPower ?? 0,
        tilt_deg: number(`${field}.tilt`, array.tilt, 0, 90, "Grad"),
        azimuth_deg: number(`${field}.azimuth`, array.azimuth, 0, 360, "Grad"),
      }
    }),
  }
  return Object.keys(errors).length > 0 ? { errors } : { input }
}
