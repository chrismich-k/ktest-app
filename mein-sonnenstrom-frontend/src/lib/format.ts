const number = new Intl.NumberFormat("de-DE", { maximumFractionDigits: 3 })

export const formatNumber = (value: number) => number.format(value)

const euros = new Intl.NumberFormat("de-DE", {
  style: "currency",
  currency: "EUR",
})

export const formatEuros = (value: number) => euros.format(value)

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

const coordinate = new Intl.NumberFormat("de-DE", {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
})

export const formatCoordinates = (latitude: number, longitude: number) =>
  `${coordinate.format(latitude)} / ${coordinate.format(longitude)}`

// "50.9412, 6.9583" as copied from a map, or "50,94 / 6,96". Rounded to two
// decimals (about 1 km) right here: an exact position never leaves the
// browser. Null if these are not two decimal numbers.
export function parseCoordinates(
  input: string,
): { latitude: number; longitude: number } | null {
  const match = /^(\d+[.,]\d+)[\s,;/]+(\d+[.,]\d+)$/.exec(
    input.replace(/[°NEO]/gi, " ").trim(),
  )
  if (!match) return null
  const [latitude, longitude] = match
    .slice(1)
    .map((text) => Math.round(Number(text.replace(",", ".")) * 100) / 100)
  return { latitude, longitude }
}
