import { useState } from "react"
import { Copy, KeyRound } from "lucide-react"
import { Button } from "@/components/ui/button"
import {
  deviceUrl,
  errorMessage,
  useCreateDeviceKey,
  useDeleteDeviceKey,
  useDeviceKey,
} from "@/lib/api"

const time = (text: string) =>
  new Date(text).toLocaleString("de-DE", {
    dateStyle: "short",
    timeStyle: "short",
  })

function Value({ label, value }: { label: string; value: string }) {
  const [copied, setCopied] = useState(false)
  return (
    <div>
      <p className="text-muted-foreground">{label}</p>
      <div className="flex flex-wrap items-center gap-2">
        <code className="min-w-0 rounded bg-muted px-1.5 py-0.5 text-xs break-all">
          {value}
        </code>
        <Button
          variant="ghost"
          size="sm"
          onClick={() =>
            // selecting it by hand still works if this is not allowed
            navigator.clipboard?.writeText(value).then(
              () => setCopied(true),
              () => setCopied(false),
            )
          }
        >
          <Copy aria-hidden="true" /> {copied ? "Kopiert" : "Kopieren"}
        </Button>
      </div>
    </div>
  )
}

// key for a device that sends meter readings by itself
export function DeviceAccess({
  systemId,
  onDone,
}: {
  systemId: string
  onDone: () => void
}) {
  const { data: current, isPending, error } = useDeviceKey(systemId)
  const create = useCreateDeviceKey(systemId)
  const remove = useDeleteDeviceKey(systemId)
  const [confirming, setConfirming] = useState<"replace" | "delete">()
  const failed = error ?? create.error ?? remove.error
  const isBusy = create.isPending || remove.isPending

  function createKey() {
    setConfirming(undefined)
    create.mutate()
  }

  return (
    <div className="space-y-3 rounded-lg border bg-muted/40 p-3">
      <div>
        <h4 className="font-medium">Gerät anbinden</h4>
        <p className="text-muted-foreground">
          Mit einem Schlüssel kann ein Gerät oder Skript Zählerstände selbst
          senden. Er gilt nur für diese Anlage und kann nur Zählerstände
          hinzufügen.
        </p>
      </div>
      {isPending && <p className="text-muted-foreground">Lade …</p>}
      {create.data && current && (
        <div className="space-y-2">
          <p className="font-medium">
            Kopiere den Schlüssel jetzt, er wird nur dieses eine Mal angezeigt.
          </p>
          <Value key={create.data.key} label="Schlüssel" value={create.data.key} />
          <Value label="Adresse" value={deviceUrl()} />
        </div>
      )}
      {current && (
        <p>
          Schlüssel vom {time(current.created_at)},{" "}
          {current.last_used_at
            ? `zuletzt benutzt am ${time(current.last_used_at)}`
            : "noch nicht benutzt"}
          .
        </p>
      )}
      {failed && (
        <p role="alert" className="text-destructive">
          {errorMessage(failed)}
        </p>
      )}
      {confirming ? (
        <div className="flex flex-wrap items-center gap-2">
          <span>Das Gerät kann dann mit dem alten Schlüssel nicht mehr senden.</span>
          <Button
            variant="destructive"
            size="sm"
            disabled={isBusy}
            onClick={() => {
              if (confirming === "replace") createKey()
              else
                remove.mutate(undefined, {
                  onSuccess: () => {
                    create.reset()
                    setConfirming(undefined)
                  },
                })
            }}
          >
            {confirming === "replace" ? "Ersetzen" : "Löschen"}
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={() => setConfirming(undefined)}
          >
            Abbrechen
          </Button>
        </div>
      ) : (
        <div className="flex flex-wrap gap-2">
          {current === null && (
            <Button size="sm" disabled={isBusy} onClick={createKey}>
              <KeyRound aria-hidden="true" /> Schlüssel erstellen
            </Button>
          )}
          {current && (
            <>
              <Button
                variant="outline"
                size="sm"
                disabled={isBusy}
                onClick={() => setConfirming("replace")}
              >
                Neuer Schlüssel
              </Button>
              <Button
                variant="ghost"
                size="sm"
                disabled={isBusy}
                onClick={() => setConfirming("delete")}
              >
                Schlüssel löschen
              </Button>
            </>
          )}
          <Button variant="outline" size="sm" onClick={onDone}>
            Schließen
          </Button>
        </div>
      )}
    </div>
  )
}
