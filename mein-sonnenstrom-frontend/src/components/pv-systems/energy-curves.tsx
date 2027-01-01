import { useState } from "react";
import type { View } from "@/components/pv-systems/curve-section";
import { DayCurveView } from "@/components/pv-systems/day-curve";
import { MonthCurveView } from "@/components/pv-systems/month-curve";
import { YearCurveView } from "@/components/pv-systems/year-curve";
import type { PvSystem } from "@/lib/api";

// without a day the newest one
type Shown =
  | { period: "day"; day?: string }
  | { period: "month"; month: string }
  | { period: "year"; year: number };

// The energy per hour of a day, per day of a month or per month of a year.
export function EnergyCurves({ system }: { system: PvSystem }) {
  const [shown, setShown] = useState<Shown>({ period: "day" });
  const [view, setView] = useState<View>("production");
  const [asTable, setAsTable] = useState(false);
  const common = {
    system,
    view,
    onView: setView,
    asTable,
    onAsTable: setAsTable,
    onDay: (day?: string) => setShown({ period: "day", day }),
    onMonth: (month: string) => setShown({ period: "month", month }),
    onYear: (year: number) => setShown({ period: "year", year }),
  };
  switch (shown.period) {
    case "day":
      return <DayCurveView {...common} day={shown.day} />;
    case "month":
      return <MonthCurveView {...common} month={shown.month} />;
    case "year":
      return <YearCurveView {...common} year={shown.year} />;
  }
}
