import {
  CurveSection,
  type CurveProps,
} from "@/components/pv-systems/curve-section";
import {
  PeriodConsumption,
  PeriodPicker,
  PeriodProduction,
} from "@/components/pv-systems/period-curves";
import { useMonthCurve, type Days } from "@/lib/api";
import {
  consumptionRows,
  DAYS,
  daysAsCurve,
  daysTotals,
  hourOf,
  MONTH_BARS,
  MONTH_PRODUCTION,
  monthName,
  productionRows,
} from "@/lib/energy-curves";

// The day a click on "Tag" leads to: the newest one with data.
const newestDay = ({ days }: Days) =>
  days.findLast((day) => day.metered_kwh !== null)?.day;

export function MonthCurveView({
  system,
  month,
  onMonth,
  onDay,
  onYear,
  ...shown
}: CurveProps & {
  month: string;
  onMonth: (month: string) => void;
  onDay: (day?: string) => void;
  onYear: (year: number) => void;
}) {
  const { data: curve, isPlaceholderData, isError } = useMonthCurve(
    system,
    month,
  );
  const common = curve && {
    period: curve,
    labels: DAYS,
    asTable: shown.asTable,
    onPick: ({ start }: { start: string }) => onDay(start),
  };
  return (
    <CurveSection
      {...shown}
      title="Monatsverlauf"
      period="month"
      onPeriod={(period) =>
        period === "year"
          ? onYear(Number((curve?.month ?? month).slice(0, 4)))
          : onDay(curve ? newestDay(curve) : undefined)
      }
      hasConsumption={!!curve && daysTotals(curve) !== null}
      navigation={
        <PeriodPicker
          what="Monat"
          periods={curve?.months ?? [month]}
          value={isPlaceholderData ? month : (curve?.month ?? month)}
          nameOf={monthName}
          onPick={onMonth}
        />
      }
    >
      {common ? (
        <>
          {shown.view === "consumption" ? (
            <PeriodConsumption
              {...common}
              name="diesen Monat"
              rows={consumptionRows(daysAsCurve(curve))}
            />
          ) : (
            <PeriodProduction
              {...common}
              rows={productionRows(curve)}
              bars={MONTH_BARS}
              listed={MONTH_PRODUCTION}
            />
          )}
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
