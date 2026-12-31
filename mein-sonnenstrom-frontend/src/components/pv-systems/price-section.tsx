import { useId, useState, type SubmitEvent } from "react"
import { Pencil, Plus, Trash2 } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Label } from "@/components/ui/label"
import { Field } from "@/components/pv-systems/field"
import {
  priceErrorMessage,
  useDeletePrice,
  usePrices,
  useSavePrice,
  type Price,
  type PriceKind,
} from "@/lib/api"
import {
  formatDate,
  formatEuros,
  formatNumber,
  parseNumber,
} from "@/lib/format"
import { toLocalTime } from "@/lib/meter-readings"

type Unit = "month" | "year"

const TEXTS: Record<
  PriceKind,
  {
    title: string
    add: string
    none: string
    energyLabel: string
    example: string
    hint?: string
    hasBasePrice: boolean
  }
> = {
  "electricity-prices": {
    title: "Strompreis",
    add: "Strompreis eintragen",
    none: "Noch keiner. Mit deinem Strompreis siehst du beim Verbrauch, was der Strom gekostet und wie viel deine Anlage gespart hat.",
    energyLabel: "Arbeitspreis (ct/kWh, brutto)",
    example: "32,5",
    hasBasePrice: true,
  },
  "feed-in-tariffs": {
    title: "Einspeisevergütung",
    add: "Vergütung eintragen",
    none: "Noch keine. Mit deiner Vergütung siehst du beim Verbrauch, was du für den eingespeisten Strom bekommst.",
    energyLabel: "Vergütung (ct/kWh)",
    example: "7,94",
    hint: "Steht auf der Abrechnung deines Netzbetreibers.",
    hasBasePrice: false,
  },
}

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
  kind,
  price,
  prices,
  firstDay,
  onDone,
}: {
  systemId: string
  kind: PriceKind
  price?: Price // to be changed
  prices: Price[]
  firstDay?: string // suggested for a new one
  onDone: () => void
}) {
  const save = useSavePrice(systemId, kind)
  const texts = TEXTS[kind]
  const base =
    price?.base_price_eur_per_year === undefined
      ? undefined
      : basePriceParts(price.base_price_eur_per_year)
  const input = (value?: number) =>
    value === undefined ? "" : String(value).replace(".", ",")
  const [from, setFrom] = useState(
    price?.valid_from ?? firstDay ?? toLocalTime(new Date()).slice(0, 10),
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
      : `Bitte gib eine Zahl in Cent ein, z. B. ${texts.example}.`,
    base:
      !texts.hasBasePrice || inRange(perYear, MAX_BASE_PRICE)
        ? undefined
        : "Bitte gib den Preis in Euro ein, z. B. 12,50.",
  }
  const shown: Partial<typeof errors> = submitted ? errors : {}

  function submit(event: SubmitEvent) {
    event.preventDefault()
    setSubmitted(true)
    if (Object.values(errors).some(Boolean) || ct === null) return
    save.mutate(
      {
        valid_from: from,
        energy_price_ct: Math.round(ct * 1000) / 1000,
        ...(perYear !== null && { base_price_eur_per_year: perYear }),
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
          ? `${texts.title} ab ${formatDate(price.valid_from)} ändern`
          : texts.add}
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
          label={texts.energyLabel}
          inputMode="decimal"
          autoComplete="off"
          value={energyPrice}
          placeholder={`z. B. ${texts.example}`}
          hint={texts.hint}
          error={shown.energy}
          onValue={setEnergyPrice}
        />
        {texts.hasBasePrice && (
          <>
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
          </>
        )}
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
          {priceErrorMessage(save.error)}
        </p>
      )}
    </form>
  )
}

function PriceRow({
  systemId,
  kind,
  price,
  next,
  onEdit,
}: {
  systemId: string
  kind: PriceKind
  price: Price
  next?: Price
  onEdit: () => void
}) {
  const remove = useDeletePrice(systemId, kind)
  const [confirming, setConfirming] = useState(false)
  const from = formatDate(price.valid_from)
  const { title } = TEXTS[kind]
  const perYear = price.base_price_eur_per_year
  const base = perYear === undefined ? undefined : basePriceParts(perYear)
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
            {formatNumber(price.energy_price_ct)} ct/kWh
            {base &&
              perYear !== undefined &&
              `, Grundpreis ${formatEuros(base.amount)} pro ${base.unit === "month" ? "Monat" : "Jahr"} (${formatEuros(perYear / 365)} pro Tag)`}
          </p>
        </div>
        {!confirming && (
          <>
            <Button
              variant="ghost"
              size="icon-sm"
              aria-label={`${title} ab ${from} ändern`}
              onClick={onEdit}
            >
              <Pencil aria-hidden="true" />
            </Button>
            <Button
              variant="ghost"
              size="icon-sm"
              aria-label={`${title} ab ${from} löschen`}
              onClick={() => setConfirming(true)}
            >
              <Trash2 aria-hidden="true" />
            </Button>
          </>
        )}
      </div>
      {confirming && (
        <div className="flex flex-wrap items-center gap-2">
          <span>Diesen Eintrag löschen?</span>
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
          {priceErrorMessage(remove.error)}
        </p>
      )}
    </li>
  )
}

// What electricity costs or what is paid for energy fed in, by time.
export function PriceSection({
  systemId,
  kind,
  firstDay,
}: {
  systemId: string
  kind: PriceKind
  // the first one probably starts then
  firstDay?: string
}) {
  const texts = TEXTS[kind]
  const { data: prices, error } = usePrices(systemId, kind)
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
      <h3 className="font-medium">{texts.title}</h3>
      {!prices && error && (
        <p className="text-destructive">{priceErrorMessage(error)}</p>
      )}
      {prices?.length === 0 && !adding && (
        <p className="text-muted-foreground">
          {texts.none}
        </p>
      )}
      {prices && prices.length > 0 && (
        <ul className="divide-y border-y">
          {prices
            .map((price, i) => (
              <PriceRow
                key={price.valid_from}
                systemId={systemId}
                kind={kind}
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
            kind={kind}
            price={edited}
            prices={prices}
            firstDay={prices.length === 0 ? firstDay : undefined}
            onDone={done}
          />
        ) : (
          <Button variant="outline" size="sm" onClick={() => setAdding(true)}>
            <Plus aria-hidden="true" /> {texts.add}
          </Button>
        ))}
    </section>
  )
}
