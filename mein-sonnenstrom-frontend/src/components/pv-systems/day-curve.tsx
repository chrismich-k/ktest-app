import { useState } from "react";
import { ChevronLeft, ChevronRight } from "lucide-react";
import {
  BarChart,
  ConsumerNote,
  Legend,
  ValueTable,
} from "@/components/pv-systems/bar-chart";
import { ConsumerShares } from "@/components/pv-systems/consumer-shares";
import { CostSummary } from "@/components/pv-systems/cost-summary";
import {
  CurveSection,
  type CurveProps,
} from "@/components/pv-systems/curve-section";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useDayCurve, type DayCurve } from "@/lib/api";
import {
  consumerSeries,
  consumptionRows,
  consumptionSeries,
  consumptionTotals,
  dayMoney,
  dayName,
  HOURS,
  PRODUCTION,
  weekday,
  type Row,
} from "@/lib/energy-curves";

type Hour = DayCurve["hours"][number];

function DayPicker({
  day,
  first,
  last,
  onPick,
}: {
  day: string;
  first: string;
  last: string;
  onPick: (day: string) => void;
}) {
  // what is typed and not a day in the range yet, e.g. the year 0202
  const [draft, setDraft] = useState<string>();
  return (
    <Input
      type="date"
      aria-label="Tag auswählen"
      className="w-36 tabular-nums"
      required
      min={first}
      max={last}
      value={draft ?? day}
      onChange={({ target: { value } }) => {
        const valid = value >= first && value <= last;
        setDraft(valid ? undefined : value);
        if (valid) onPick(value);
      }}
      onBlur={() => setDraft(undefined)}
    />
  );
}

// the hours with sun, and one around them
function productionRows({ hours }: DayCurve): Row[] {
  const rows: Row[] = hours.map((hour) => ({
    start: hour.start,
    values: Object.fromEntries(PRODUCTION.map(({ key }) => [key, hour[key]])),
  }));
  const lit = rows.flatMap(({ values }, i) =>
    PRODUCTION.some(({ key }) => (values[key] ?? 0) > 0.005) ? [i] : [],
  );
  if (lit.length === 0) return rows;
  return rows.slice(Math.max(lit[0] - 1, 0), lit[lit.length - 1] + 2);
}

// a series' sum if no hour of the day misses it
function total(
  hours: Hour[],
  key: "metered_kwh" | "computed_kwh" | "forecast_kwh",
) {
  if (hours.some((hour) => hour[key] === null)) return null;
  return hours.reduce((sum, hour) => sum + (hour[key] ?? 0), 0);
}

function Production({
  curve,
  asTable,
}: {
  curve: DayCurve;
  asTable: boolean;
}) {
  const rows = productionRows(curve);
  return (
    <>
      <Legend
        listed={PRODUCTION}
        totals={{
          metered_kwh: total(curve.hours, "metered_kwh"),
          computed_kwh: total(curve.hours, "computed_kwh"),
          forecast_kwh: total(curve.hours, "forecast_kwh"),
        }}
      />
      {asTable ? (
        <ValueTable rows={rows} labels={HOURS} listed={PRODUCTION} />
      ) : (
        <BarChart
          rows={rows}
          labels={HOURS}
          up={PRODUCTION}
          listed={PRODUCTION}
        />
      )}
      <p className="text-xs text-muted-foreground">
        kWh je Stunde. Gemessen: aus den Zählerständen deines Geräts. Berechnet:
        mit dem Wetter, das tatsächlich kam (Satellit, folgt nach etwa drei
        Tagen). Prognose: mit der Wettervorhersage vom Vortag. Wo Daten fehlen,
        fehlt der Balken.
      </p>
    </>
  );
}

function Consumption({
  curve,
  asTable,
}: {
  curve: DayCurve;
  asTable: boolean;
}) {
  const rows = consumptionRows(curve);
  const totals = consumptionTotals(curve);
  const { up, down, listed } = consumptionSeries(curve.has_battery);
  const beside = consumerSeries(curve);
  const money = dayMoney(curve);
  if (rows.every(({ values }) => values.own === null))
    return (
      <p className="text-muted-foreground">
        Für diesen Tag fehlen Zählerstände von Netzbezug
        {curve.has_battery ? ", Einspeisung oder Akku" : " oder Einspeisung"}.
      </p>
    );
  return (
    <>
      {totals && totals.ownShare !== null && (
        <p>
          {Math.round(totals.ownShare * 100)} % des Verbrauchs kamen vom eigenen
          Dach{totals.until !== null && ` (Stand ${totals.until} Uhr)`}.
        </p>
      )}
      <CostSummary money={money} />
      <Legend listed={listed} totals={totals?.values ?? {}} />
      {beside.length > 0 && (
        <Legend
          title="Verbraucher"
          listed={beside}
          totals={totals?.values ?? {}}
        />
      )}
      {asTable ? (
        <ValueTable rows={rows} labels={HOURS} listed={[...listed, ...beside]} />
      ) : (
        <BarChart
          rows={rows}
          labels={HOURS}
          up={up}
          down={down}
          beside={beside}
          listed={listed}
          stacked
        />
      )}
      <p className="text-xs text-muted-foreground">
        kWh je Stunde. {" "}
        {!asTable &&
          `Über der Linie: dein Verbrauch. Darunter: was ${curve.has_battery ? "in den Akku und " : ""}ins Netz ging. `}
        {curve.has_battery
          ? "Strom aus dem Akku zählt als selbst verbraucht, auch wenn ein Teil davon ins Netz gegangen sein könnte. Je nach Gerät sind die Akku-Werte pro Stunde nur Näherungen. "
          : "Eigenverbrauch ist, was erzeugt, aber nicht eingespeist wurde. "}
        {beside.length > 0 && <ConsumerNote asTable={asTable} />}
        {money.grid &&
          "Die Ersparnis ist der Eigenverbrauch mal Arbeitspreis. "}
        Wo Zählerstände fehlen, fehlt auch der Wert.
      </p>
      <ConsumerShares curve={curve} />
    </>
  );
}

// Hours of a day with readings from a device; nothing without such a day.
export function DayCurveView({
  system,
  day,
  onDay,
  onMonth,
  onYear,
  ...shown
}: CurveProps & {
  day?: string;
  onDay: (day?: string) => void;
  // to those of the day
  onMonth: (month: string) => void;
  onYear: (year: number) => void;
}) {
  const { data: curve, isPlaceholderData } = useDayCurve(system, day);
  if (!curve) return null;
  // while a day loads, the field already shows it
  const picked = isPlaceholderData && day ? day : curve.day;
  const Curve = shown.view === "consumption" ? Consumption : Production;
  return (
    <CurveSection
      {...shown}
      title="Tagesverlauf"
      period="day"
      onPeriod={(period) =>
        period === "year"
          ? onYear(Number(curve.day.slice(0, 4)))
          : onMonth(curve.day.slice(0, 7))
      }
      // only for those who have the other meters, too
      hasConsumption={consumptionRows(curve).some(
        ({ values }) => values.own !== null,
      )}
      navigation={
        <>
          {curve.next_day && (
            <Button variant="ghost" size="sm" onClick={() => onDay(undefined)}>
              Neuester Tag
            </Button>
          )}
          <div className="flex items-center gap-2">
            <Button
              variant="ghost"
              size="icon"
              aria-label="Tag davor"
              disabled={!curve.previous_day || isPlaceholderData}
              onClick={() => onDay(curve.previous_day ?? undefined)}
            >
              <ChevronLeft aria-hidden="true" />
            </Button>
            <span className="w-6 text-right">{weekday(picked)}</span>
            <DayPicker
              day={picked}
              first={curve.first_day}
              last={curve.last_day}
              onPick={onDay}
            />
            <Button
              variant="ghost"
              size="icon"
              aria-label="Tag danach"
              disabled={!curve.next_day || isPlaceholderData}
              onClick={() => onDay(curve.next_day ?? undefined)}
            >
              <ChevronRight aria-hidden="true" />
            </Button>
          </div>
        </>
      }
    >
      {day && !isPlaceholderData && day !== curve.day && (
        <p role="status" className="text-muted-foreground">
          Für den {dayName(day)} gibt es zu wenige Zählerstände. Gezeigt wird
          der nächstgelegene Tag mit Daten.
        </p>
      )}
      <Curve curve={curve} asTable={shown.asTable} />
    </CurveSection>
  );
}
