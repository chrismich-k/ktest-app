import { useState } from "react";
import type { View } from "@/components/pv-systems/curve-section";
import { DayCurveView } from "@/components/pv-systems/day-curve";
import { MonthCurveView } from "@/components/pv-systems/month-curve";
import type { PvSystem } from "@/lib/api";

// The energy per hour of a day or per day of a month.
export function EnergyCurves({ system }: { system: PvSystem }) {
  const [day, setDay] = useState<string>();
  // the days of a month are shown while there is one
  const [month, setMonth] = useState<string>();
  const [view, setView] = useState<View>("production");
  const [asTable, setAsTable] = useState(false);
  const common = {
    system,
    view,
    onView: setView,
    asTable,
    onAsTable: setAsTable,
  };
  return month ? (
    <MonthCurveView
      {...common}
      month={month}
      onMonth={setMonth}
      onDay={(picked) => {
        setDay(picked);
        setMonth(undefined);
      }}
    />
  ) : (
    <DayCurveView {...common} day={day} onDay={setDay} onPeriod={setMonth} />
  );
}
