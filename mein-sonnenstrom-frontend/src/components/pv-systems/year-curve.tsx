import {
  CurveSection,
  type CurveProps,
} from "@/components/pv-systems/curve-section";
import {
  PeriodConsumption,
  PeriodPicker,
  PeriodProduction,
} from "@/components/pv-systems/period-curves";
import { useYearCurve } from "@/lib/api";
import {
  daysTotals,
  hourOf,
  MONTHS,
  PRODUCTION,
  yearConsumptionRows,
  yearProductionRows,
} from "@/lib/energy-curves";

export function YearCurveView({
  system,
  year,
  onYear,
  onMonth,
  onDay,
  ...shown
}: CurveProps & {
  year: number;
  onYear: (year: number) => void;
  onMonth: (month: string) => void;
  onDay: (day?: string) => void;
}) {
  const { data: curve, isPlaceholderData, isError } = useYearCurve(system, year);
  const newestMonth = curve?.months.at(-1);
  const newestDay = curve?.days.findLast((day) => day.metered_kwh !== null);
  const common = curve && {
    period: curve,
    labels: MONTHS,
    asTable: shown.asTable,
    // other months have nothing to show
    onPick: ({ start }: { start: string }) => {
      if (curve.months.includes(start)) onMonth(start);
    },
  };
  return (
    <CurveSection
      {...shown}
      title="Jahresverlauf"
      period="year"
      onPeriod={(period) =>
        period === "month" && newestMonth
          ? onMonth(newestMonth)
          : onDay(newestDay?.day)
      }
      hasConsumption={!!curve && daysTotals(curve) !== null}
      navigation={
        <PeriodPicker
          what="Jahr"
          periods={(curve?.years ?? [year]).map(String)}
          value={String(isPlaceholderData ? year : (curve?.year ?? year))}
          nameOf={(name) => name}
          onPick={(name) => onYear(Number(name))}
        />
      }
    >
      {common ? (
        <>
          {shown.view === "consumption" ? (
            <PeriodConsumption
              {...common}
              name="dieses Jahr"
              rows={yearConsumptionRows(curve)}
            />
          ) : (
            <PeriodProduction
              {...common}
              rows={yearProductionRows(curve)}
              bars={PRODUCTION}
              listed={PRODUCTION}
            />
          )}
          <p className="text-xs text-muted-foreground">
            Steht neben einem Monat eine Zahl von Tagen, zählen nur diese: An
            den anderen fehlen Zählerstände.{" "}
            {shown.view === "production" &&
              "Berechnung und Prognose erscheinen erst, wenn sie für alle gemessenen Tage vorliegen. "}
            {curve.until !== null &&
              hourOf(curve.until) > 0 &&
              `Der neueste Tag zählt bis ${hourOf(curve.until)} Uhr. `}
            {!shown.asTable &&
              "Ein Klick auf einen Monat öffnet seinen Monatsverlauf, am Handy zweimal tippen."}
          </p>
        </>
      ) : (
        <p role="status" className="text-muted-foreground">
          {isError
            ? "Das Jahr konnte nicht geladen werden."
            : "Das Jahr wird geladen …"}
        </p>
      )}
    </CurveSection>
  );
}
