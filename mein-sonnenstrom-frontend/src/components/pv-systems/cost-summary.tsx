import type { Costs } from "@/lib/energy-curves";
import { formatEuros } from "@/lib/format";

function Amount({
  label,
  value,
  note,
}: {
  label: string;
  value: number;
  note: string;
}) {
  return (
    <div className="flex-1 basis-48 rounded-lg border px-3 py-2">
      <dt className="text-xs text-muted-foreground">{label}</dt>
      <dd>
        <span className="text-lg font-medium tabular-nums">
          {formatEuros(value)}
        </span>
        <span className="block text-xs text-muted-foreground">{note}</span>
      </dd>
    </div>
  );
}

// What electricity cost and what the PV system saved.
export function CostSummary({ costs }: { costs: Costs }) {
  return (
    <dl className="flex flex-wrap gap-2">
      <Amount
        label="Stromkosten"
        value={costs.total}
        note={`Netzbezug ${formatEuros(costs.imported)} + Grundpreis ${formatEuros(costs.basePrice)}`}
      />
      <Amount
        label="Ersparnis"
        value={costs.saved}
        note="Eigenverbrauch, den du nicht kaufen musstest"
      />
    </dl>
  );
}
