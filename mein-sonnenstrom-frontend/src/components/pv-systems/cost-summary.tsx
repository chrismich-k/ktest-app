import { formatKwh, type Money } from "@/lib/energy-curves";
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

// What electricity cost and what the PV system saved and earned; nothing
// without prices.
export function CostSummary({
  money: { grid, feedIn, ownUse },
}: {
  money: Money;
}) {
  if (!grid && !feedIn) return null;
  return (
    <dl
      className={`gap-2 ${grid && ownUse ? "grid sm:grid-cols-2" : "flex flex-wrap"}`}
    >
      {grid && (
        <>
          <Amount
            label="Stromkosten"
            value={grid.total}
            note={`Netzbezug ${formatEuros(grid.imported)} + Grundpreis ${formatEuros(grid.basePrice)}`}
          />
          <Amount
            label="Ersparnis"
            value={grid.saved}
            note="Eigenverbrauch, den du nicht kaufen musstest"
          />
        </>
      )}
      {feedIn && (
        <Amount
          label="Einspeisevergütung"
          value={feedIn.paid}
          note={`für ${formatKwh(feedIn.energy)} ins Netz`}
        />
      )}
      {ownUse && (
        <Amount
          label="Vergüteter Eigenverbrauch"
          value={ownUse.paid}
          note={`für ${formatKwh(ownUse.energy)}, erzeugt und nicht eingespeist`}
        />
      )}
    </dl>
  );
}

// Days of a month or year the amounts do not cover, if there are any.
export function MissingPrices({
  days,
  what,
  amounts,
}: {
  days: number;
  what: string;
  amounts: string;
}) {
  if (days === 0) return null;
  return (
    <p className="text-muted-foreground">
      {days === 1 ? "Ein Tag" : `${days} Tage`} ohne {what}{" "}
      {days === 1 ? "zählt" : "zählen"} bei {amounts} nicht mit.
    </p>
  );
}
