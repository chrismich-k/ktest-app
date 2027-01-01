import { ChevronLeft, ChevronRight } from "lucide-react";
import {
  BarChart,
  ConsumerNote,
  Legend,
  ValueTable,
} from "@/components/pv-systems/bar-chart";
import { ConsumerShares } from "@/components/pv-systems/consumer-shares";
import {
  CostSummary,
  MissingPrices,
} from "@/components/pv-systems/cost-summary";
import { Button } from "@/components/ui/button";
import type { Days } from "@/lib/api";
import {
  consumerSeries,
  consumptionSeries,
  daysAsCurve,
  daysMoney,
  daysTotals,
  productionTotals,
  type Labels,
  type Row,
  type Series,
} from "@/lib/energy-curves";

// What the curves of a month and of a year have in common: both are made of
// days, shown one by one or summed up per month.
type Props = {
  period: Days;
  rows: Row[];
  labels: Labels;
  asTable: boolean;
  onPick: (row: Row) => void;
};

export function PeriodProduction({
  period,
  rows,
  labels,
  bars,
  listed,
  asTable,
  onPick,
}: Props & { bars: Series[]; listed: Series[] }) {
  return (
    <>
      <Legend listed={listed} totals={productionTotals(period)} />
      {asTable ? (
        <ValueTable
          rows={rows}
          labels={labels}
          listed={listed}
          onPick={onPick}
        />
      ) : (
        <BarChart
          rows={rows}
          labels={labels}
          up={bars}
          listed={listed}
          onPick={onPick}
        />
      )}
      <p className="text-xs text-muted-foreground">
        kWh je {labels.column}. Gemessen: aus den Zählerständen deines Geräts.
        Berechnet: mit dem Wetter, das tatsächlich kam (Satellit, folgt nach
        etwa drei Tagen). Prognose: mit der Wettervorhersage vom jeweiligen
        Vortag. Wo Daten fehlen, fehlt der Balken.
      </p>
    </>
  );
}

export function PeriodConsumption({
  period,
  name,
  rows,
  labels,
  asTable,
  onPick,
}: Props & { name: string }) {
  const { has_battery } = period;
  const totals = daysTotals(period);
  const { up, down, listed } = consumptionSeries(has_battery);
  const beside = consumerSeries(daysAsCurve(period));
  const money = daysMoney(period);
  if (!totals)
    return (
      <p className="text-muted-foreground">
        Für {name} fehlen Zählerstände von Netzbezug
        {has_battery ? ", Einspeisung oder Akku" : " oder Einspeisung"}.
      </p>
    );
  return (
    <>
      <p>
        {totals.ownShare !== null &&
          `${Math.round(totals.ownShare * 100)} % des Verbrauchs kamen vom eigenen Dach. `}
        {totals.days < period.days.length &&
          `Die Summen gelten für ${totals.days === 1 ? "einen Tag" : `${totals.days} Tage`} mit allen Zählerständen.`}
      </p>
      <CostSummary money={money} />
      {money.grid && (
        <MissingPrices
          days={money.withoutPrice}
          what="eingetragenen Strompreis"
          amounts="Stromkosten und Ersparnis"
        />
      )}
      {money.feedIn && (
        <MissingPrices
          days={money.withoutTariff}
          what="eingetragene Vergütung"
          amounts="der Einspeisevergütung"
        />
      )}
      <Legend listed={listed} totals={totals.values} />
      {beside.length > 0 && (
        <Legend title="Verbraucher" listed={beside} totals={totals.values} />
      )}
      {asTable ? (
        <ValueTable
          rows={rows}
          labels={labels}
          listed={[...listed, ...beside]}
          onPick={onPick}
        />
      ) : (
        <BarChart
          rows={rows}
          labels={labels}
          up={up}
          down={down}
          beside={beside}
          listed={listed}
          stacked
          onPick={onPick}
        />
      )}
      <p className="text-xs text-muted-foreground">
        kWh je {labels.column}.{" "}
        {!asTable &&
          `Über der Linie: dein Verbrauch. Darunter: was ${has_battery ? "in den Akku und " : ""}ins Netz ging. `}
        {has_battery
          ? "Strom aus dem Akku zählt als selbst verbraucht, auch wenn ein Teil davon ins Netz gegangen sein könnte. "
          : "Eigenverbrauch ist, was erzeugt, aber nicht eingespeist wurde. "}
        {beside.length > 0 && <ConsumerNote asTable={asTable} />}
        {money.grid &&
          "Die Ersparnis ist der Eigenverbrauch mal Arbeitspreis. "}
        Wo Zählerstände fehlen, fehlt auch der Wert.
      </p>
      <ConsumerShares curve={daysAsCurve(period)} />
    </>
  );
}

// To the one before or after, or any other with data; `periods` are in the
// order of time.
export function PeriodPicker({
  what,
  periods,
  value,
  nameOf,
  onPick,
}: {
  what: string;
  periods: string[];
  value: string;
  nameOf: (period: string) => string;
  onPick: (period: string) => void;
}) {
  const at = periods.indexOf(value);
  return (
    <div className="flex items-center gap-2">
      <Button
        variant="ghost"
        size="icon"
        aria-label={`${what} davor`}
        disabled={at <= 0}
        onClick={() => onPick(periods[at - 1])}
      >
        <ChevronLeft aria-hidden="true" />
      </Button>
      <select
        aria-label={`${what} auswählen`}
        value={periods[at]}
        onChange={({ target }) => onPick(target.value)}
        className="h-8 w-40 rounded-lg border border-input bg-background px-2 text-base outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50 md:text-sm"
      >
        {periods.toReversed().map((period) => (
          <option key={period} value={period}>
            {nameOf(period)}
          </option>
        ))}
      </select>
      <Button
        variant="ghost"
        size="icon"
        aria-label={`${what} danach`}
        disabled={at < 0 || at >= periods.length - 1}
        onClick={() => onPick(periods[at + 1])}
      >
        <ChevronRight aria-hidden="true" />
      </Button>
    </div>
  );
}
