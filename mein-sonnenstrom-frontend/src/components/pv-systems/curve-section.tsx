import type { ReactNode } from "react";
import { Button } from "@/components/ui/button";
import type { PvSystem } from "@/lib/api";

export type View = "production" | "consumption";
export type Period = "day" | "month" | "year";

// what the curves of a day, a month and a year have in common
export type CurveProps = {
  system: PvSystem;
  view: View;
  onView: (view: View) => void;
  asTable: boolean;
  onAsTable: (asTable: boolean) => void;
};

function Choice<T extends string>({
  options,
  value,
  onValue,
}: {
  options: Record<T, string>;
  value: T;
  onValue: (value: T) => void;
}) {
  return (
    <div className="flex gap-1">
      {(Object.keys(options) as T[]).map((name) => (
        <Button
          key={name}
          variant={value === name ? "secondary" : "ghost"}
          size="sm"
          aria-pressed={value === name}
          onClick={() => {
            if (value !== name) onValue(name);
          }}
        >
          {options[name]}
        </Button>
      ))}
    </div>
  );
}

// Heading, navigation and choices around a curve.
export function CurveSection({
  title,
  navigation,
  period,
  onPeriod,
  hasConsumption,
  view,
  onView,
  asTable,
  onAsTable,
  children,
}: Omit<CurveProps, "system"> & {
  title: string;
  navigation: ReactNode;
  period: Period;
  // only for another one than the shown
  onPeriod: (period: Period) => void;
  hasConsumption: boolean;
  children: ReactNode;
}) {
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        <h4 className="mr-auto font-medium">{title}</h4>
        {navigation}
      </div>
      <div className="flex flex-wrap justify-between gap-1">
        <Choice
          options={{ day: "Tag", month: "Monat", year: "Jahr" }}
          value={period}
          onValue={onPeriod}
        />
        {(hasConsumption || view === "consumption") && (
          <Choice
            options={{ production: "Erzeugung", consumption: "Verbrauch" }}
            value={view}
            onValue={onView}
          />
        )}
      </div>
      {children}
      <Button variant="ghost" size="sm" onClick={() => onAsTable(!asTable)}>
        {asTable ? "Als Diagramm" : "Als Tabelle"}
      </Button>
    </div>
  );
}
