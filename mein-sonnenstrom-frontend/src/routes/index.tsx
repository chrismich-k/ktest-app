import { createFileRoute, Link } from '@tanstack/react-router'

export const Route = createFileRoute('/')({
  component: () => (
    <div className="max-w-2xl space-y-3">
      <h1 className="text-2xl font-bold">meinSonnenstrom</h1>
      <p>
        Hier kannst du die Grunddaten deiner PV-Anlage pflegen: Leistung,
        Ausrichtung und Neigung. Auf Wunsch übernimmst du die Angaben aus dem
        Marktstammdatenregister und verfeinerst sie anschließend.
      </p>
      <p>
        <Link to="/meine-anlage" className="font-medium underline">
          Zu meiner Anlage
        </Link>
      </p>
    </div>
  ),
})
