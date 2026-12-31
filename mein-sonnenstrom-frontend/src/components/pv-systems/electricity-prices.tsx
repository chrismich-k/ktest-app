import { useId, useState, type SubmitEvent } from "react"
import { Pencil, Plus, Trash2 } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Label } from "@/components/ui/label"
import { Field } from "@/components/pv-systems/field"
import {
  electricityPriceErrorMessage,
  useDeleteElectricityPrice,
  useElectricityPrices,
  useSaveElectricityPrice,
  type ElectricityPrice,
} from "@/lib/api"
import {
  formatDate,
  formatEuros,
  formatNumber,
  parseNumber,
} from "@/lib/format"
import { toLocalTime } from "@/lib/meter-readings"

type Unit = "month" | "year"

// limits of the API
const MAX_ENERGY_PRICE = 500
const MAX_BASE_PRICE = 10_000

// base prices are stored per year; as an amount per month if that is exact
function basePriceParts(perYear: number): { amount: number; unit: Unit } {
  const cents = Math.round(perYear * 100)
  return cents % 12 === 0
    ? { amount: cents / 1200, unit: "month" }
    : { amount: perYear, unit: "year" }
}

const dayBefore = (day: string) => {
  const date = new Date(`${day}T12:00:00Z`)
  date.setUTCDate(date.getUTCDate() - 1)
  return date.toISOString().slice(0, 10)
}

const inRange = (value: number | null, max: number) =>
  value !== null && value <= max

function PriceForm({
  systemId,
  price,
  prices,
  onDone,
}: {
  systemId: string
  price?: ElectricityPrice // to be changed
  prices: ElectricityPrice[]
  onDone: () => void
}) {
  const save = useSaveElectricityPrice(systemId)
  const base = price && basePriceParts(price.base_price_eur_per_year)
  const input = (value?: number) =>
    value === undefined ? "" : String(value).replace(".", ",")
  const [from, setFrom] = useState(
    price?.valid_from ?? toLocalTime(new Date()).slice(0, 10),
  )
  const [energyPrice, setEnergyPrice] = useState(input(price?.energy_price_ct))
  const [basePrice, setBasePrice] = useState(input(base?.amount))
  const [unit, setUnit] = useState<Unit>(base?.unit ?? "month")
  const [submitted, setSubmitted] = useState(false)
  const unitId = useId()

  const ct = parseNumber(energyPrice)
  const amount = parseNumber(basePrice)
  const perYear =
    amount === null ? null : Math.round(amount * (unit === "month" ? 1200 : 100)) / 100
  const errors: Record<"from" | "energy" | "base", string | undefined> = {
    from:
      from === ""
        ? "Bitte gib ein Datum ein."
        : !price && prices.some(({ valid_from }) => valid_from === from)
          ? "Ab diesem Tag gibt es schon einen Preis. Du kannst ihn in der Liste ändern."
          : undefined,
    energy: inRange(ct, MAX_ENERGY_PRICE)
      ? undefined
      : "Bitte gib den Preis in Cent ein, z. B. 32,5.",
    base: inRange(perYear, MAX_BASE_PRICE)
      ? undefined
      : "Bitte gib den Preis in Euro ein, z. B. 12,50.",
  }
  const shown: Partial<typeof errors> = submitted ? errors : {}

  function submit(event: SubmitEvent) {
    event.preventDefault()
    setSubmitted(true)
    if (Object.values(errors).some(Boolean) || ct === null || perYear === null)
      return
    save.mutate(
      {
        valid_from: from,
        energy_price_ct: Math.round(ct * 1000) / 1000,
        base_price_eur_per_year: perYear,
      },
      { onSuccess: onDone },
    )
  }

  return (
    <form
      onSubmit={submit}
      noValidate
      className="space-y-3 rounded-lg border bg-muted/40 p-3"
    >
      <h4 className="font-medium">
        {price
          ? `Strompreis ab ${formatDate(price.valid_from)} ändern`
          : "Strompreis eintragen"}
      </h4>
      <div className="grid gap-3 sm:grid-cols-2">
        {!price && (
          <Field
            label="Gültig ab"
            type="date"
            value={from}
            hint="Gilt ab 0 Uhr, bis der nächste Preis beginnt."
            error={shown.from}
            onValue={setFrom}
          />
        )}
        <Field
          label="Arbeitspreis (ct/kWh, brutto)"
          inputMode="decimal"
          autoComplete="off"
          value={energyPrice}
          placeholder="z. B. 32,5"
          error={shown.energy}
          onValue={setEnergyPrice}
        />
        <Field
          label="Grundpreis (€, brutto)"
          inputMode="decimal"
          autoComplete="off"
          value={basePrice}
          placeholder="z. B. 12,50"
          hint={
            errors.base || perYear === null
              ? undefined
              : `${formatEuros(perYear / 365)} pro Tag`
          }
          error={shown.base}
          onValue={setBasePrice}
        />
        <div className="space-y-1.5">
          <Label htmlFor={unitId}>Grundpreis gilt</Label>
          <select
            id={unitId}
            value={unit}
            onChange={({ target }) => setUnit(target.value as Unit)}
            className="h-8 w-full rounded-lg border border-input bg-background px-2 text-base outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50 md:text-sm"
          >
            <option value="month">pro Monat</option>
            <option value="year">pro Jahr</option>
          </select>
        </div>
      </div>
      <div className="flex gap-2">
        <Button type="submit" size="sm" disabled={save.isPending}>
          Speichern
        </Button>
        <Button type="button" variant="outline" size="sm" onClick={onDone}>
          Abbrechen
        </Button>
      </div>
      {save.isError && (
        <p role="alert" className="text-destructive">
          {electricityPriceErrorMessage(save.error)}
        </p>
      )}
    </form>
  )
}

function PriceRow({
  systemId,
  price,
  next,
  onEdit,
}: {
  systemId: string
  price: ElectricityPrice
  next?: ElectricityPrice
  onEdit: () => void
}) {
  const remove = useDeleteElectricityPrice(systemId)
  const [confirming, setConfirming] = useState(false)
  const from = formatDate(price.valid_from)
  const { amount, unit } = basePriceParts(price.base_price_eur_per_year)
  return (
    <li className="space-y-2 py-2">
      <div className="flex items-center gap-1">
        <div className="mr-auto min-w-0">
          <p className="font-medium">
            {next
              ? `${from} bis ${formatDate(dayBefore(next.valid_from))}`
              : `Ab ${from}`}
          </p>
          <p className="text-xs text-muted-foreground">
            {formatNumber(price.energy_price_ct)} ct/kWh, Grundpreis{" "}
            {formatEuros(amount)} pro {unit === "month" ? "Monat" : "Jahr"} (
            {formatEuros(price.base_price_eur_per_year / 365)} pro Tag)
          </p>
        </div>
        {!confirming && (
          <>
            <Button
              variant="ghost"
              size="icon-sm"
              aria-label={`Strompreis ab ${from} ändern`}
              onClick={onEdit}
            >
              <Pencil aria-hidden="true" />
            </Button>
            <Button
              variant="ghost"
              size="icon-sm"
              aria-label={`Strompreis ab ${from} löschen`}
              onClick={() => setConfirming(true)}
            >
              <Trash2 aria-hidden="true" />
            </Button>
          </>
        )}
      </div>
      {confirming && (
        <div className="flex flex-wrap items-center gap-2">
          <span>Diesen Strompreis löschen?</span>
          <Button
            variant="destructive"
            size="sm"
            disabled={remove.isPending}
            onClick={() => remove.mutate(price.valid_from)}
          >
            Löschen
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={() => setConfirming(false)}
          >
            Abbrechen
          </Button>
        </div>
      )}
      {remove.isError && (
        <p role="alert" className="text-destructive">
          {electricityPriceErrorMessage(remove.error)}
        </p>
      )}
    </li>
  )
}

export function ElectricityPrices({ systemId }: { systemId: string }) {
  const { data: prices, error } = useElectricityPrices(systemId)
  // the day the price to be changed starts on
  const [editing, setEditing] = useState<string>()
  const [adding, setAdding] = useState(false)
  const edited = prices?.find(({ valid_from }) => valid_from === editing)
  const done = () => {
    setEditing(undefined)
    setAdding(false)
  }
  return (
    <section className="space-y-3 border-t pt-4">
      <h3 className="font-medium">Strompreis</h3>
      {!prices && error && (
        <p className="text-destructive">{electricityPriceErrorMessage(error)}</p>
      )}
      {prices?.length === 0 && !adding && (
        <p className="text-muted-foreground">
          Noch keiner. Mit deinem Strompreis siehst du beim Verbrauch, was der
          Strom gekostet und wie viel deine Anlage gespart hat.
        </p>
      )}
      {prices && prices.length > 0 && (
        <ul className="divide-y border-y">
          {prices
            .map((price, i) => (
              <PriceRow
                key={price.valid_from}
                systemId={systemId}
                price={price}
                next={prices[i + 1]}
                onEdit={() => {
                  setAdding(false)
                  setEditing(price.valid_from)
                }}
              />
            ))
            .reverse()}
        </ul>
      )}
      {prices &&
        (adding || edited ? (
          <PriceForm
            key={edited?.valid_from}
            systemId={systemId}
            price={edited}
            prices={prices}
            onDone={done}
          />
        ) : (
          <Button variant="outline" size="sm" onClick={() => setAdding(true)}>
            <Plus aria-hidden="true" /> Strompreis eintragen
          </Button>
        ))}
    </section>
  )
}
