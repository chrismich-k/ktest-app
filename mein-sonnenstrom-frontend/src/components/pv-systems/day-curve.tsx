import { useState } from "react";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  HourChart,
  HourTable,
  Legend,
} from "@/components/pv-systems/hour-chart";
import { useDayCurve, type DayCurve, type PvSystem } from "@/lib/api";
import {
  consumptionRows,
  consumptionTotals,
  type HourRow,
  type Series,
} from "@/lib/day-curve";

const PRODUCTION = [
  { key: "metered_kwh", name: "Gemessen", color: "bg-series-1" },
  { key: "computed_kwh", name: "Berechnet", color: "bg-series-2" },
  { key: "forecast_kwh", name: "Prognose", color: "bg-series-3" },
] as const;

const OWN: Series = {
  key: "own",
  name: "Eigenverbrauch",
  wrapped: "Eigen\u00adverbrauch",
  color: "bg-series-3",
};
const IMPORT: Series = {
  key: "import",
  name: "Netzbezug",
  color: "bg-series-2",
};
const FEED_IN: Series = {
  key: "feed_in",
  name: "Einspeisung",
  wrapped: "Ein\u00adspeisung",
  color: "bg-series-1",
};
const CONSUMPTION = [
  { key: "consumption", name: "Verbrauch" },
  OWN,
  IMPORT,
  FEED_IN,
];
// listed, not drawn: the bars show what the house used and what was fed in
const BATTERY: Series[] = [
  { key: "charge", name: "Akku geladen", wrapped: "Akku ge\u00adladen" },
  { key: "discharge", name: "Akku entladen", wrapped: "Akku ent\u00adladen" },
];

const dayText = (day: string, options: Intl.DateTimeFormatOptions) =>
  new Date(`${day}T12:00:00Z`).toLocaleDateString("de-DE", {
    ...options,
    timeZone: "UTC",
  });

const dayName = (day: string) =>
  dayText(day, { day: "2-digit", month: "2-digit", year: "numeric" });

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
function productionRows({ hours }: DayCurve): HourRow[] {
  const rows = hours.map(({ start, ...values }) => ({ start, values }));
  const lit = rows.flatMap(({ values }, i) =>
    PRODUCTION.some(({ key }) => (values[key] ?? 0) > 0.005) ? [i] : [],
  );
  if (lit.length === 0) return rows;
  return rows.slice(Math.max(lit[0] - 1, 0), lit[lit.length - 1] + 2);
}

// a series' sum if no hour of the day misses it
function total(
  hours: DayCurve["hours"],
  key: (typeof PRODUCTION)[number]["key"],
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
  const listed = [...PRODUCTION];
  const rows = productionRows(curve);
  return (
    <>
      <Legend
        listed={listed}
        totals={Object.fromEntries(
          listed.map(({ key }) => [key, total(curve.hours, key)]),
        )}
      />
      {asTable ? (
        <HourTable rows={rows} listed={listed} />
      ) : (
        <HourChart rows={rows} up={listed} listed={listed} />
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
  const listed = curve.has_battery
    ? [...CONSUMPTION, ...BATTERY]
    : CONSUMPTION;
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
      <Legend listed={listed} totals={totals?.values ?? {}} />
      {asTable ? (
        <HourTable rows={rows} listed={listed} />
      ) : (
        <HourChart
          rows={rows}
          up={[OWN, IMPORT]}
          down={FEED_IN}
          listed={listed}
          stacked
        />
      )}
      <p className="text-xs text-muted-foreground">
        kWh je Stunde. {" "}
        {!asTable &&
          "Über der Linie: dein Verbrauch. Darunter: was ins Netz ging. "}
        {curve.has_battery
          ? "Eigenverbrauch ist, was direkt vom Dach oder aus dem Akku kam und nicht eingespeist wurde. "
          : "Eigenverbrauch ist, was erzeugt, aber nicht eingespeist wurde. "}
        Wo Zählerstände fehlen, fehlt auch der Wert.
      </p>
    </>
  );
}

// Hours of a day with readings from a device; nothing without such a day.
export function DayCurveView({ system }: { system: PvSystem }) {
  const [day, setDay] = useState<string>();
  const [asTable, setAsTable] = useState(false);
  const [view, setView] = useState<"production" | "consumption">("production");
  const { data: curve, isPlaceholderData } = useDayCurve(system, day);
  if (!curve) return null;
  // only for those who have the other meters, too
  const hasViews =
    view === "consumption" ||
    consumptionRows(curve).some(({ values }) => values.own !== null);
  const View = view === "consumption" ? Consumption : Production;
  // while a day loads, the field already shows it
  const shown = isPlaceholderData && day ? day : curve.day;
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        <h4 className="mr-auto font-medium">Tagesverlauf</h4>
        {curve.next_day && (
          <Button variant="ghost" size="sm" onClick={() => setDay(undefined)}>
            Neuester Tag
          </Button>
        )}
        <div className="flex items-center gap-2">
          <Button
            variant="ghost"
            size="icon"
            aria-label="Tag davor"
            disabled={!curve.previous_day || isPlaceholderData}
            onClick={() => setDay(curve.previous_day ?? undefined)}
          >
            <ChevronLeft aria-hidden="true" />
          </Button>
          <span className="w-6 text-right">
            {dayText(shown, { weekday: "short" })}
          </span>
          <DayPicker
            day={shown}
            first={curve.first_day}
            last={curve.last_day}
            onPick={setDay}
          />
          <Button
            variant="ghost"
            size="icon"
            aria-label="Tag danach"
            disabled={!curve.next_day || isPlaceholderData}
            onClick={() => setDay(curve.next_day ?? undefined)}
          >
            <ChevronRight aria-hidden="true" />
          </Button>
        </div>
      </div>
      {day && !isPlaceholderData && day !== curve.day && (
        <p role="status" className="text-muted-foreground">
          Für den {dayName(day)} gibt es zu wenige Zählerstände. Gezeigt wird
          der nächstgelegene Tag mit Daten.
        </p>
      )}
      {hasViews && (
        <div className="flex gap-1">
          {(["production", "consumption"] as const).map((name) => (
            <Button
              key={name}
              variant={view === name ? "secondary" : "ghost"}
              size="sm"
              aria-pressed={view === name}
              onClick={() => setView(name)}
            >
              {name === "production" ? "Erzeugung" : "Verbrauch"}
            </Button>
          ))}
        </div>
      )}
      <View curve={curve} asTable={asTable} />
      <Button variant="ghost" size="sm" onClick={() => setAsTable(!asTable)}>
        {asTable ? "Als Diagramm" : "Als Tabelle"}
      </Button>
    </div>
  );
}
