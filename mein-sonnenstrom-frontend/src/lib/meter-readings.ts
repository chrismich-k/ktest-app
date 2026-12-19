import type { Meter, MeterReading, MeterReadingInput } from "@/lib/api"
import { formatDate, formatNumber } from "@/lib/format"

export const meterName: Record<Meter, string> = {
  production: "Erzeugung",
  feed_in: "Einspeisung",
}

// Times are handled as German local time, "yyyy-mm-ddThh:mm:ss", whatever
// the time zone of the browser: this is what people read off their clock.
// In this form they can also be compared as strings.
const berlin = new Intl.DateTimeFormat("sv-SE", {
  timeZone: "Europe/Berlin",
  dateStyle: "short",
  timeStyle: "medium",
})

export const toLocalTime = (date: Date) => berlin.format(date).replace(" ", "T")

// without seconds, and without the time if it is midnight
export function formatTime(localTime: string) {
  const [date, time] = localTime.split("T")
  return time.startsWith("00:00")
    ? formatDate(date)
    : `${formatDate(date)}, ${time.slice(0, 5)}`
}

const days = (from: string, to: string) =>
  (Date.parse(`${to}Z`) - Date.parse(`${from}Z`)) / 86_400_000

// "71.768,8", "71768,8" or "71768.8". A dot before exactly three digits
// separates thousands: meters rarely show three decimals.
export function parseEnergy(input: string): number | null {
  const text = input.trim().replace(/\s*kWh$/i, "")
  if (/^[1-9]\d{0,2}(\.\d{3})+(,\d+)?$/.test(text))
    return Number(text.replaceAll(".", "").replace(",", "."))
  return /^\d+([.,]\d+)?$/.test(text) ? Number(text.replace(",", ".")) : null
}

// "01.10.26", "1.10.2026" or "2026-10-01"; null if there is no such day
function parseDate(input: string): string | null {
  const german = /^(\d{1,2})\.(\d{1,2})\.(\d{4}|\d{2})$/.exec(input)
  const [year, month, day] = german
    ? [german[3].padStart(4, "20"), german[2], german[1]]
    : (/^(\d{4})-(\d{2})-(\d{2})$/.exec(input)?.slice(1) ?? [])
  if (!year) return null
  const date = `${year}-${month.padStart(2, "0")}-${day.padStart(2, "0")}`
  const parsed = new Date(`${date}T00:00:00Z`)
  return !Number.isNaN(parsed.getTime()) &&
    parsed.toISOString().startsWith(date)
    ? date
    : null
}

function parseTime(input: string): string | null {
  const match = /^([01]?\d|2[0-3]):([0-5]\d)(?::([0-5]\d))?$/.exec(input)
  return match && `${match[1].padStart(2, "0")}:${match[2]}:${match[3] ?? "00"}`
}

// Reads lines of date, optional time and reading, separated by tabs,
// semicolons or spaces, as copied from a spreadsheet. A first line without
// any digits is a heading.
export function parseReadings(
  text: string,
  meter: Meter,
): { readings: MeterReadingInput[]; problems: string[] } {
  const readings: MeterReadingInput[] = []
  const problems: string[] = []
  text.split(/\r?\n/).forEach((line, index) => {
    const cells = line
      .replace(/^\uFEFF/, "")
      .replaceAll('"', "")
      .replace(/\s*kWh\s*$/i, "")
      .split(/[\s;T]+/)
      .filter(Boolean)
    if (cells.length === 0 || (index === 0 && !/\d/.test(line))) return
    const date = parseDate(cells[0])
    const time = cells.length === 3 ? parseTime(cells[1]) : "00:00:00"
    const energy = parseEnergy(cells[cells.length - 1])
    const wrong =
      cells.length < 2 || cells.length > 3
        ? "erwartet werden Datum, Uhrzeit (freiwillig) und Zählerstand"
        : date === null
          ? `„${cells[0]}“ ist kein Datum`
          : time === null
            ? `„${cells[1]}“ ist keine Uhrzeit`
            : energy === null
              ? `„${cells[cells.length - 1]}“ ist kein Zählerstand`
              : null
    if (wrong) problems.push(`Zeile ${index + 1}: ${wrong}.`)
    else
      readings.push({
        meter,
        read_at: `${date}T${time}`,
        energy_kwh: Math.round(energy! * 1000) / 1000,
      })
  })
  return { readings, problems }
}

// more than any PV system in Germany yields on its best days
const MAX_DAILY_YIELD = 9 // kWh per kWp

// What the API would reject (problems, see meter_readings.py there) and
// what is probably a typo (warnings).
export function checkReadings(
  stored: MeterReading[],
  added: MeterReadingInput[],
  peakPower: number,
): { problems: string[]; warnings: string[]; unchanged: number } {
  const problems: string[] = []
  const warnings: string[] = []
  let unchanged = 0
  const now = toLocalTime(new Date())

  for (const meter of ["production", "feed_in"] as const) {
    const states = new Map<string, { energy: number; isNew: boolean }>()
    for (const reading of stored)
      if (reading.meter === meter)
        states.set(toLocalTime(new Date(reading.read_at)), {
          energy: reading.energy_kwh,
          isNew: false,
        })
    for (const { read_at, energy_kwh, ...reading } of added) {
      if (reading.meter !== meter) continue
      const known = states.get(read_at)
      if (read_at > now)
        problems.push(`${formatTime(read_at)} liegt in der Zukunft.`)
      else if (read_at < "1990")
        problems.push(`${formatTime(read_at)} liegt zu weit zurück.`)
      else if (known === undefined)
        states.set(read_at, { energy: energy_kwh, isNew: true })
      else if (known.energy === energy_kwh) unchanged += 1
      else
        problems.push(
          `${formatTime(read_at)}: ${formatNumber(energy_kwh)} kWh, aber für diesen Zeitpunkt gibt es schon ${formatNumber(known.energy)} kWh.`,
        )
    }

    const ordered = [...states].sort(([a], [b]) => (a < b ? -1 : 1))
    ordered.forEach(([at, state], index) => {
      if (index === 0) return
      const [beforeAt, before] = ordered[index - 1]
      if (!state.isNew && !before.isNew) return
      const pair = `${formatTime(beforeAt)}: ${formatNumber(before.energy)} kWh, ${formatTime(at)}: ${formatNumber(state.energy)} kWh`
      const energy = state.energy - before.energy
      const limit = MAX_DAILY_YIELD * peakPower * (days(beforeAt, at) + 1)
      if (energy < 0)
        problems.push(
          `${pair}. Ein Zähler läuft nicht rückwärts, stimmen Datum und Wert?`,
        )
      else if (peakPower > 0 && energy > limit)
        warnings.push(
          `${pair}. Das ist mehr, als die Anlage in dieser Zeit liefern kann.`,
        )
    })
  }
  return { problems, warnings, unchanged }
}

type State = {
  reading: MeterReading
  energy: number | null // since the reading before
}

export type ReadingRow = {
  at: string // local time
  production?: State
  feed_in?: State
  // what was not fed in since the last row with both meters
  selfConsumption: { energy: number; share: number | null } | null
}

// Both meters are rarely read in the same second.
const SAME_TIME_MS = 15 * 60_000

// Readings of both meters side by side, in the order of their times.
export function readingRows(readings: MeterReading[]): ReadingRow[] {
  const rows: (ReadingRow & { ms: number })[] = []
  const last: Partial<Record<Meter, MeterReading>> = {}
  let lastBoth: ReadingRow | undefined
  for (const reading of readings) {
    const { meter } = reading
    const before = last[meter]
    last[meter] = reading
    const ms = Date.parse(reading.read_at)
    let row = rows.at(-1)
    if (!row || row[meter] || ms - row.ms > SAME_TIME_MS) {
      row = { ms, at: toLocalTime(new Date(ms)), selfConsumption: null }
      rows.push(row)
    }
    row[meter] = {
      reading,
      energy: before ? reading.energy_kwh - before.energy_kwh : null,
    }
    if (!row.production || !row.feed_in) continue
    if (lastBoth?.production && lastBoth.feed_in) {
      const produced =
        row.production.reading.energy_kwh -
        lastBoth.production.reading.energy_kwh
      const fedIn =
        row.feed_in.reading.energy_kwh - lastBoth.feed_in.reading.energy_kwh
      row.selfConsumption = {
        energy: produced - fedIn,
        share: produced > 0 ? (produced - fedIn) / produced : null,
      }
    }
    lastBoth = row
  }
  return rows
}
