import { useState } from "react"
import { Plus } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { PvSystemCard } from "@/components/pv-systems/pv-system-card"
import { PvSystemForm } from "@/components/pv-systems/pv-system-form"
import { errorMessage, usePvSystems } from "@/lib/api"

export function PvSystemList() {
  const { data: systems, isPending, error } = usePvSystems()
  const [adding, setAdding] = useState(false)

  if (isPending) return <p className="text-muted-foreground">Lade …</p>
  // keeps the list (and an open form) if only a later refresh failed
  if (!systems)
    return <p className="text-destructive">{error && errorMessage(error)}</p>

  return (
    <div className="space-y-4">
      {systems.map((system) => (
        <PvSystemCard key={system.id} system={system} />
      ))}
      {adding ? (
        <Card>
          <CardHeader>
            <CardTitle>Neue Anlage</CardTitle>
          </CardHeader>
          <CardContent>
            <PvSystemForm onDone={() => setAdding(false)} />
          </CardContent>
        </Card>
      ) : (
        <>
          {systems.length === 0 && (
            <p>Du hast noch keine PV-Anlage eingetragen.</p>
          )}
          <Button onClick={() => setAdding(true)}>
            <Plus aria-hidden="true" /> Anlage hinzufügen
          </Button>
        </>
      )}
    </div>
  )
}
