import type { MastrUnit, PvSystem, PvSystemInput } from "@/lib/api"
import { directionName, formatCoordinates, parseCoordinates, parseNumber } from "@/lib/format"
import { estimatedTilt } from "@/lib/mastr"

// the form as typed; numbers are parsed on submit
export type ArrayValues = {
  key: string // React key, also for arrays not saved yet
  id?: string
  name: string
  peakPower: string
  tilt: string
  azimuth: string
  mastrNumber: string | null
}

export type SystemValues = {
  name: string
  postalCode: string
  municipalityKey: string // "" if not chosen
  coordinates: string
  commissionedOn: string
  inverterPower: string
  arrays: ArrayValues[]
}

// message per field: "name", "arrays.<key>.tilt", ...
export type Errors = Record<string, string>

export const text = (value: number | null) =>
  value === null ? "" : String(value).replace(".", ",")

export const newArray = (name: string): ArrayValues => ({
  key: crypto.randomUUID(),
  name,
  peakPower: "",
  tilt: "",
  azimuth: "",
  mastrNumber: null,
})

export const toValues = (system?: PvSystem): SystemValues => ({
  name: system?.name ?? "",
  postalCode: system?.postal_code ?? "",
  municipalityKey: system?.municipality_key ?? "",
  coordinates:
    system?.latitude != null && system.longitude != null
      ? formatCoordinates(system.latitude, system.longitude)
      : "",
  commissionedOn: system?.commissioned_on ?? "",
  inverterPower: text(system?.inverter_power_kw ?? null),
  arrays: system?.arrays.map((array) => ({
    key: array.id,
    id: array.id,
    name: array.name,
    peakPower: text(array.peak_power_kwp),
    tilt: text(array.tilt_deg),
    azimuth: text(array.azimuth_deg),
    mastrNumber: array.mastr_number,
  })) ?? [newArray("Dach")],
})

const isBlank = (array: ArrayValues) =>
  !array.id && !array.mastrNumber && !array.peakPower && !array.tilt && !array.azimuth

export const canLink = (array: ArrayValues) =>
  !array.mastrNumber && !isBlank(array)

// empty fields of the PV system only: what the user typed stays
const fillFrom = (values: SystemValues, unit: MastrUnit): SystemValues => ({
  ...values,
  postalCode: values.postalCode || (unit.postal_code ?? ""),
  commissionedOn: values.commissionedOn || (unit.commissioned_on ?? ""),
  inverterPower: values.inverterPower || text(unit.inverter_power_kw),
})

// the unit's areas as new arrays, instead of those still blank
export function addUnit(values: SystemValues, unit: MastrUnit): SystemValues {
  const [first, ...others] = unit.areas
  return {
    ...fillFrom(values, unit),
    arrays: [
      ...values.arrays.filter((array) => !isBlank(array)),
      ...unit.areas.map((area) => ({
        ...newArray(
          others.length > 0 && area.azimuth_deg !== null
            ? directionName(area.azimuth_deg)
            : area === first
              ? "Dach"
              : "Weitere Fläche",
        ),
        // how the power is divided is not in the MaStR
        peakPower: others.length > 0 ? "" : text(unit.gross_power_kwp),
        tilt: text(estimatedTilt(area)),
        azimuth: text(area.azimuth_deg),
        mastrNumber: unit.mastr_number,
      })),
    ],
  }
}

export const linkUnit = (
  values: SystemValues,
  unit: MastrUnit,
): SystemValues => ({
  ...fillFrom(values, unit),
  arrays: values.arrays
    .filter((array) => !isBlank(array))
    .map((array) =>
      canLink(array) ? { ...array, mastrNumber: unit.mastr_number } : array,
    ),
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

  const coordinates = parseCoordinates(values.coordinates)
  if (values.coordinates.trim() !== "") {
    if (coordinates === null)
      errors.coordinates = "Bitte gib Breite und Länge ein, z. B. 50,94 / 6,96."
    else if (
      coordinates.latitude < 47.2 ||
      coordinates.latitude > 55.1 ||
      coordinates.longitude < 5.8 ||
      coordinates.longitude > 15.1
    )
      errors.coordinates =
        "Der Ort liegt nicht in Deutschland. Die Breite steht zuerst."
  }

  const input: PvSystemInput = {
    name: name("name", values.name),
    postal_code: postalCode || null,
    municipality_key: values.municipalityKey || null,
    latitude: coordinates?.latitude ?? null,
    longitude: coordinates?.longitude ?? null,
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
        mastr_number: array.mastrNumber,
      }
    }),
  }
  return Object.keys(errors).length > 0 ? { errors } : { input }
}
