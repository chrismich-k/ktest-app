import type { Meter, MeterReading, MeterReadingInput } from "@/lib/api"
import { formatDate, formatNumber } from "@/lib/format"

export const meterName: Record<Meter, string> = {
  production: "Erzeugung",
  feed_in: "Einspeisung",
  grid_import: "Netzbezug",
  battery_charge: "Akku-Ladung",
  battery_discharge: "Akku-Entladung",
}

export const METERS = [
  "production",
  "feed_in",
  "grid_import",
  "battery_charge",
  "battery_discharge",
] as const

export const isBattery = (meter: Meter) =>
  meter === "battery_charge" || meter === "battery_discharge"

// Times are handled as German local time, "yyyy-mm-ddThh:mm:ss", whatever
// the time zone of the browser: this is what people read off their clock.
// In this form they can also be compared as strings.
const berlin = new Intl.DateTimeFormat("sv-SE", {
  timeZone: "Europe/Berlin",
  dateStyle: "short",
  timeStyle: "medium",
})

export const toLocalTime = (date: Date) => berlin.format(date).replace(" ", "T")

// "2026-10-01T10:53:00+02:00", or without an offset German local time. In
// the hour that comes twice when summer time ends that is the first one, as
// in the API.
export function toTimestamp(time: string): number {
  if (/(Z|[+-]\d{2}:\d{2})$/.test(time)) return Date.parse(time)
  const summer = Date.parse(`${time}+02:00`)
  return toLocalTime(new Date(summer)) === time
    ? summer
    : Date.parse(`${time}+01:00`)
}

// without seconds, and without the time if it is midnight
export function formatTime(localTime: string) {
  const [date, time] = localTime.split("T")
  return time.startsWith("00:00")
    ? formatDate(date)
    : `${formatDate(date)}, ${time.slice(0, 5)}`
}

const DAY_MS = 86_400_000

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

// A line of the export: time with an offset and reading. Here a dot is always
// a decimal point.
const EXPORTED =
  /^(\d{4}-\d{2}-\d{2})[T ](\d{2}:\d{2}(?::\d{2})?)(Z|[+-]\d{2}:\d{2})\s*[,;\s]\s*(\d+(?:[.,]\d+)?)$/

function parseExported(line: string) {
  const match = EXPORTED.exec(line.replaceAll('"', "").trim())
  const date = match && parseDate(match[1])
  const time = match && parseTime(match[2])
  return date && time
    ? {
        read_at: `${date}T${time}${match[3]}`,
        energy: Number(match[4].replace(",", ".")),
      }
    : null
}

// Reads the export, or lines of date, optional time and reading, separated by tabs,
// semicolons or spaces, as copied from a spreadsheet. A first line without
// any digits is a heading.
export function parseReadings(
  text: string,
  meter: Meter,
): { readings: MeterReadingInput[]; problems: string[] } {
  const readings: MeterReadingInput[] = []
  const problems: string[] = []
  const add = (read_at: string, energy: number) =>
    readings.push({
      meter,
      read_at,
      energy_kwh: Math.round(energy * 1000) / 1000,
    })
  text.split(/\r?\n/).forEach((line, index) => {
    const exported = parseExported(line)
    if (exported) {
      add(exported.read_at, exported.energy)
      return
    }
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
    else add(`${date}T${time}`, energy!)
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
  const now = Date.now()
  const format = (at: number) => formatTime(toLocalTime(new Date(at)))

  for (const meter of METERS) {
    const states = new Map<number, { energy: number; isNew: boolean }>()
    for (const reading of stored)
      if (reading.meter === meter)
        states.set(Date.parse(reading.read_at), {
          energy: reading.energy_kwh,
          isNew: false,
        })
    for (const { read_at, energy_kwh, ...reading } of added) {
      if (reading.meter !== meter) continue
      const at = toTimestamp(read_at)
      const known = states.get(at)
      if (at > now) problems.push(`${format(at)} liegt in der Zukunft.`)
      else if (read_at < "1990")
        problems.push(`${format(at)} liegt zu weit zurück.`)
      else if (known === undefined)
        states.set(at, { energy: energy_kwh, isNew: true })
      else if (known.energy === energy_kwh) unchanged += 1
      else
        problems.push(
          `${format(at)}: ${formatNumber(energy_kwh)} kWh, aber für diesen Zeitpunkt gibt es schon ${formatNumber(known.energy)} kWh.`,
        )
    }

    const ordered = [...states].sort(([a], [b]) => a - b)
    ordered.forEach(([at, state], index) => {
      if (index === 0) return
      const [beforeAt, before] = ordered[index - 1]
      if (!state.isNew && !before.isNew) return
      const pair = `${format(beforeAt)}: ${formatNumber(before.energy)} kWh, ${format(at)}: ${formatNumber(state.energy)} kWh`
      const energy = state.energy - before.energy
      const limit = MAX_DAILY_YIELD * peakPower * ((at - beforeAt) / DAY_MS + 1)
      if (energy < 0)
        problems.push(
          `${pair}. Ein Zähler läuft nicht rückwärts, stimmen Datum und Wert?`,
        )
      else if (
        (meter === "production" || meter === "feed_in") &&
        peakPower > 0 &&
        energy > limit
      )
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
  grid_import?: State
  battery_charge?: State
  battery_discharge?: State
  // from the PV system or its battery and not fed in, since the last row with
  // these meters
  selfConsumption: { energy: number; share: number | null } | null
  // of the household, since the last row with all meters
  consumption: number | null
}

// The meters are rarely read in the same second.
const SAME_TIME_MS = 15 * 60_000

// Energy between the readings of a meter in two rows.
function between(before: ReadingRow, row: ReadingRow, meter: Meter) {
  const [first, last] = [before[meter], row[meter]]
  return first && last
    ? last.reading.energy_kwh - first.reading.energy_kwh
    : null
}

const difference = (a: number | null, b: number | null) =>
  a === null || b === null ? null : a - b

// Whether a reading belongs to the readings after it rather than to the row
// before: devices that send every 15 minutes are not in step to the second.
function isNearerToNext(
  readings: MeterReading[],
  index: number,
  row: ReadingRow & { ms: number },
) {
  const ms = Date.parse(readings[index].read_at)
  for (let i = index + 1; i < readings.length; i++) {
    if (Date.parse(readings[i].read_at) - ms >= ms - row.ms) return false
    if (row[readings[i].meter]) return true
  }
  return false
}

// Readings of all meters side by side, in the order of their times.
export function readingRows(readings: MeterReading[]): ReadingRow[] {
  const rows: (ReadingRow & { ms: number })[] = []
  const last: Partial<Record<Meter, MeterReading>> = {}
  readings.forEach((reading, index) => {
    const { meter } = reading
    const before = last[meter]
    last[meter] = reading
    const ms = Date.parse(reading.read_at)
    let row = rows.at(-1)
    if (
      !row ||
      row[meter] ||
      ms - row.ms > SAME_TIME_MS ||
      isNearerToNext(readings, index, row)
    ) {
      row = { ms, at: toLocalTime(new Date(ms)), selfConsumption: null, consumption: null }
      rows.push(row)
    }
    row[meter] = {
      reading,
      energy: before ? reading.energy_kwh - before.energy_kwh : null,
    }
  })

  let lastBoth: ReadingRow | undefined
  let lastAll: ReadingRow | undefined
  let hasBattery = false
  for (const row of rows) {
    hasBattery ||= Boolean(row.battery_charge || row.battery_discharge)
    if (!row.production || !row.feed_in) continue
    // without the battery's meters the difference would mean nothing
    if (hasBattery && !(row.battery_charge && row.battery_discharge)) continue
    const own = (before: ReadingRow) => {
      const stored = hasBattery
        ? difference(
            between(before, row, "battery_charge"),
            between(before, row, "battery_discharge"),
          )
        : 0
      return difference(
        difference(
          between(before, row, "production"),
          between(before, row, "feed_in"),
        ),
        stored,
      )
    }
    if (lastBoth) {
      const produced = between(lastBoth, row, "production")!
      const energy = own(lastBoth)
      if (energy !== null)
        row.selfConsumption = {
          energy,
          // of a battery's energy a part was produced before
          share: produced > 0 && !hasBattery ? energy / produced : null,
        }
    }
    lastBoth = row
    if (!row.grid_import) continue
    const energy = lastAll ? own(lastAll) : null
    if (lastAll && energy !== null)
      row.consumption = energy + between(lastAll, row, "grid_import")!
    lastAll = row
  }
  return rows
}
