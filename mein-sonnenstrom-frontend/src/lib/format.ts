const number = new Intl.NumberFormat("de-DE", { maximumFractionDigits: 3 })

export const formatNumber = (value: number) => number.format(value)

// yyyy-mm-dd as dd.mm.yyyy, without a detour over time zones
export const formatDate = (date: string) => date.split("-").reverse().join(".")

const directions = [
  "Nord",
  "Nordost",
  "Ost",
  "Südost",
  "Süd",
  "Südwest",
  "West",
  "Nordwest",
]

// compass direction closest to an azimuth (0 = north, clockwise)
export const directionName = (azimuth: number) =>
  directions[Math.round(azimuth / 45) % 8]

// German input: "9,9" or "9.9"; null if it is not a plain number. A dot
// before exactly three digits could be a thousands separator ("1.000").
export function parseNumber(input: string): number | null {
  const text = input.trim()
  if (!/^\d+([.,]\d+)?$/.test(text) || /^[1-9]\d{0,2}\.\d{3}$/.test(text))
    return null
  return Number(text.replace(",", "."))
}
