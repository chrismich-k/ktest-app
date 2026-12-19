// Comparison of a PV system with its units in the MaStR. The user's own
// data always counts; differences are only shown.

import type { MastrArea, MastrUnit, PvSystem } from "@/lib/api"
import { directionName, formatDate, formatNumber } from "@/lib/format"

// "see 900 000..." as the MaStR writes it, or null if it cannot be a unit
export function parseMastrNumber(input: string): string | null {
  const number = input.replace(/\s/g, "").toUpperCase()
  return /^SEE[0-9]{12}$/.test(number) ? number : null
}

export function tiltRange({ tilt_min_deg: min, tilt_max_deg: max }: MastrArea) {
  if (min === null || max === null) return null
  return min === max ? `${min}°` : `${min} bis ${max}°`
}

// the middle of the range as a first estimate
export const estimatedTilt = ({ tilt_min_deg: min, tilt_max_deg: max }: MastrArea) =>
  min === null || max === null ? null : (min + max) / 2

export function describeArea(area: MastrArea) {
  const tilt = tiltRange(area)
  return (
    [
      area.azimuth_deg !== null && directionName(area.azimuth_deg),
      tilt && `${tilt} Neigung`,
    ]
      .filter(Boolean)
      .join(", ") || "keine feste Ausrichtung angegeben"
  )
}

const statusNames: Record<string, string> = {
  InPlanung: "in Planung",
  VoruebergehendStillgelegt: "vorübergehend stillgelegt",
  EndgueltigStillgelegt: "endgültig stillgelegt",
}

// null for units in normal operation
export const unusualStatus = (unit: MastrUnit) =>
  statusNames[unit.operating_status ?? ""] ?? null

function matches(array: PvSystem["arrays"][number], area: MastrArea) {
  const { tilt_deg: tilt, azimuth_deg: azimuth } = array
  const { tilt_min_deg: min, tilt_max_deg: max } = area
  const turn = Math.abs((azimuth ?? 0) - (area.azimuth_deg ?? 0))
  return (
    (azimuth === null ||
      area.azimuth_deg === null ||
      // eight directions: up to 22.5 degrees on either side
      Math.min(turn, 360 - turn) <= 22.5) &&
    (tilt === null || min === null || max === null || (min <= tilt && tilt <= max))
  )
}

// differs by more than rounding
const differ = (a: number, b: number) => Math.abs(a - b) > 0.05

// German sentences, empty if everything fits
export function differences(system: PvSystem): string[] {
  const units = system.mastr_units
  const result: string[] = []

  for (const unit of units) {
    const arrays = system.arrays.filter(
      (array) => array.mastr_number === unit.mastr_number,
    )
    const power = arrays.reduce((sum, array) => sum + array.peak_power_kwp, 0)
    if (differ(power, unit.gross_power_kwp))
      result.push(
        `Modulleistung: bei dir ${formatNumber(power)} kWp, im MaStR ${formatNumber(unit.gross_power_kwp)} kWp (${unit.mastr_number})`,
      )
    for (const array of arrays)
      if (!unit.areas.some((area) => matches(array, area)))
        result.push(
          `${array.name}: im MaStR ${unit.areas.map(describeArea).join(" oder ")}`,
        )
  }

  // these describe the whole PV system: only comparable if all of it is linked
  if (units.length > 0 && system.arrays.every((array) => array.mastr_number)) {
    const inverters = units.map((unit) => unit.inverter_power_kw)
    const known = inverters.filter((power) => power !== null)
    const inverterPower = known.reduce((sum, power) => sum + power, 0)
    if (
      system.inverter_power_kw !== null &&
      known.length === inverters.length &&
      differ(system.inverter_power_kw, inverterPower)
    )
      result.push(
        `Wechselrichter: bei dir ${formatNumber(system.inverter_power_kw)} kW, im MaStR ${formatNumber(inverterPower)} kW`,
      )

    // the PV system is as old as its first unit
    const [first] = units
      .map((unit) => unit.commissioned_on)
      .filter((date) => date !== null)
      .sort()
    if (system.commissioned_on && first && system.commissioned_on !== first)
      result.push(
        `Inbetriebnahme: bei dir ${formatDate(system.commissioned_on)}, im MaStR ${formatDate(first)}`,
      )
  }

  const postalCodes = units.map((unit) => unit.postal_code).filter(Boolean)
  if (
    system.postal_code &&
    postalCodes.length > 0 &&
    !postalCodes.includes(system.postal_code)
  )
    result.push(
      `Postleitzahl: bei dir ${system.postal_code}, im MaStR ${postalCodes.join(", ")}`,
    )
  return result
}
