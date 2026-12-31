import { ChevronLeft, ChevronRight } from "lucide-react";
import {
  BarChart,
  ConsumerNote,
  Legend,
  ValueTable,
} from "@/components/pv-systems/bar-chart";
import {
  CostSummary,
  MissingPrices,
} from "@/components/pv-systems/cost-summary";
import {
  CurveSection,
  type CurveProps,
} from "@/components/pv-systems/curve-section";
import { Button } from "@/components/ui/button";
import { useMonthCurve, type MonthCurve } from "@/lib/api";
import {
  consumerSeries,
  consumptionRows,
  consumptionSeries,
  DAYS,
  hourOf,
  MONTH_BARS,
  MONTH_PRODUCTION,
  monthAsCurve,
  monthMoney,
  monthName,
  monthTotals,
  productionTotals,
  type Row,
} from "@/lib/energy-curves";

type Props = {
  month: MonthCurve;
  asTable: boolean;
  onPick: (row: Row) => void;
};

function Production({ month, asTable, onPick }: Props) {
  const rows: Row[] = month.days.map((day) => ({
    start: day.day,
    values: Object.fromEntries(
      MONTH_PRODUCTION.map(({ key }) => [key, day[key]]),
    ),
  }));
  return (
    <>
      <Legend listed={MONTH_PRODUCTION} totals={productionTotals(month)} />
      {asTable ? (
        <ValueTable
          rows={rows}
          labels={DAYS}
          listed={MONTH_PRODUCTION}
          onPick={onPick}
        />
      ) : (
        <BarChart
          rows={rows}
          labels={DAYS}
          up={MONTH_BARS}
          listed={MONTH_PRODUCTION}
          onPick={onPick}
        />
      )}
      <p className="text-xs text-muted-foreground">
        kWh je Tag. Gemessen: aus den Zählerständen deines Geräts. Berechnet:
        mit dem Wetter, das tatsächlich kam (Satellit, folgt nach etwa drei
        Tagen). Prognose: mit der Wettervorhersage vom jeweiligen Vortag. Wo
        Daten fehlen, fehlt der Balken.
      </p>
    </>
  );
}

function Consumption({ month, asTable, onPick }: Props) {
  const rows = consumptionRows(monthAsCurve(month));
  const totals = monthTotals(month);
  const { up, down, listed } = consumptionSeries(month.has_battery);
  const beside = consumerSeries(monthAsCurve(month));
  const money = monthMoney(month);
  if (!totals)
    return (
      <p className="text-muted-foreground">
        Für diesen Monat fehlen Zählerstände von Netzbezug
        {month.has_battery ? ", Einspeisung oder Akku" : " oder Einspeisung"}.
      </p>
    );
  return (
    <>
      <p>
        {totals.ownShare !== null &&
          `${Math.round(totals.ownShare * 100)} % des Verbrauchs kamen vom eigenen Dach. `}
        {totals.days < rows.length &&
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
          labels={DAYS}
          listed={[...listed, ...beside]}
          onPick={onPick}
        />
      ) : (
        <BarChart
          rows={rows}
          labels={DAYS}
          up={up}
          down={down}
          beside={beside}
          listed={listed}
          stacked
          onPick={onPick}
        />
      )}
      <p className="text-xs text-muted-foreground">
        kWh je Tag.{" "}
        {!asTable &&
          `Über der Linie: dein Verbrauch. Darunter: was ${month.has_battery ? "in den Akku und " : ""}ins Netz ging. `}
        {month.has_battery
          ? "Strom aus dem Akku zählt als selbst verbraucht, auch wenn ein Teil davon ins Netz gegangen sein könnte. "
          : "Eigenverbrauch ist, was erzeugt, aber nicht eingespeist wurde. "}
        {beside.length > 0 && <ConsumerNote asTable={asTable} />}
        {money.grid &&
          "Die Ersparnis ist der Eigenverbrauch mal Arbeitspreis. "}
        Wo Zählerstände fehlen, fehlt auch der Wert.
      </p>
    </>
  );
}

// The day a click on "Tag" leads to: the newest one of the month with data.
const newestDay = ({ days }: MonthCurve) =>
  days.findLast((day) => day.metered_kwh !== null)?.day;

export function MonthCurveView({
  system,
  month,
  onMonth,
  onDay,
  ...shown
}: CurveProps & {
  month: string;
  onMonth: (month: string) => void;
  onDay: (day?: string) => void;
}) {
  const { data: curve, isPlaceholderData, isError } = useMonthCurve(
    system,
    month,
  );
  const months = curve?.months ?? [month];
  const at = months.indexOf(isPlaceholderData ? month : (curve?.month ?? month));
  const Curve = shown.view === "consumption" ? Consumption : Production;
  return (
    <CurveSection
      {...shown}
      title="Monatsverlauf"
      period="month"
      onPeriod={() => onDay(curve ? newestDay(curve) : undefined)}
      hasConsumption={!!curve && monthTotals(curve) !== null}
      navigation={
        <div className="flex items-center gap-2">
          <Button
            variant="ghost"
            size="icon"
            aria-label="Monat davor"
            disabled={at <= 0}
            onClick={() => onMonth(months[at - 1])}
          >
            <ChevronLeft aria-hidden="true" />
          </Button>
          <select
            aria-label="Monat auswählen"
            value={months[at]}
            onChange={({ target }) => onMonth(target.value)}
            className="h-8 w-40 rounded-lg border border-input bg-background px-2 text-base outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50 md:text-sm"
          >
            {months.toReversed().map((name) => (
              <option key={name} value={name}>
                {monthName(name)}
              </option>
            ))}
          </select>
          <Button
            variant="ghost"
            size="icon"
            aria-label="Monat danach"
            disabled={at < 0 || at >= months.length - 1}
            onClick={() => onMonth(months[at + 1])}
          >
            <ChevronRight aria-hidden="true" />
          </Button>
        </div>
      }
    >
      {curve ? (
        <>
          <Curve
            month={curve}
            asTable={shown.asTable}
            onPick={({ start }) => onDay(start)}
          />
          <p className="text-xs text-muted-foreground">
            {curve.until !== null &&
              hourOf(curve.until) > 0 &&
              `Der neueste Tag zählt bis ${hourOf(curve.until)} Uhr. `}
            {!shown.asTable &&
              "Ein Klick auf einen Tag öffnet seinen Tagesverlauf, am Handy zweimal tippen."}
          </p>
        </>
      ) : (
        <p role="status" className="text-muted-foreground">
          {isError
            ? "Der Monat konnte nicht geladen werden."
            : "Der Monat wird geladen …"}
        </p>
      )}
    </CurveSection>
  );
}
