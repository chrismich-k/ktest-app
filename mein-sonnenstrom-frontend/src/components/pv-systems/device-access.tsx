import { useState, type SubmitEvent } from "react"
import { Copy, KeyRound, Trash2 } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Field } from "@/components/pv-systems/field"
import {
  consumerUrl,
  deviceUrl,
  errorMessage,
  useCreateDeviceKey,
  useConsumers,
  useDeleteConsumer,
  useDeleteDeviceKey,
  useDeviceKeys,
  type Consumer,
  type DeviceKey,
} from "@/lib/api"
import { formatKwh } from "@/lib/energy-curves"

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

function KeyRow({ systemId, item }: { systemId: string; item: DeviceKey }) {
  const remove = useDeleteDeviceKey(systemId)
  const [confirming, setConfirming] = useState(false)
  return (
    <li className="space-y-2 py-2">
      <div className="flex items-center justify-between gap-2">
        <div className="min-w-0">
          <p className="font-medium break-words">{item.name}</p>
          <p className="text-xs text-muted-foreground">
            Schlüssel vom {time(item.created_at)},{" "}
            {item.last_used_at
              ? `zuletzt benutzt am ${time(item.last_used_at)}`
              : "noch nicht benutzt"}
          </p>
        </div>
        {!confirming && (
          <Button
            variant="ghost"
            size="icon-sm"
            aria-label={`Schlüssel „${item.name}“ löschen`}
            onClick={() => setConfirming(true)}
          >
            <Trash2 aria-hidden="true" />
          </Button>
        )}
      </div>
      {confirming && (
        <div className="flex flex-wrap items-center gap-2">
          <span>Das Gerät kann dann nicht mehr senden.</span>
          <Button
            variant="destructive"
            size="sm"
            disabled={remove.isPending}
            onClick={() => remove.mutate(item.id)}
          >
            Löschen
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={() => setConfirming(false)}
          >
            Abbrechen
          </Button>
        </div>
      )}
      {remove.isError && (
        <p role="alert" className="text-destructive">
          {errorMessage(remove.error)}
        </p>
      )}
    </li>
  )
}

function ConsumerRow({ systemId, item }: { systemId: string; item: Consumer }) {
  const remove = useDeleteConsumer(systemId)
  const [confirming, setConfirming] = useState(false)
  return (
    <li className="space-y-2 py-2">
      <div className="flex items-center justify-between gap-2">
        <div className="min-w-0">
          <p className="font-medium break-words">{item.name}</p>
          {item.last_read_at && (
            <p className="text-xs text-muted-foreground">
              {formatKwh(item.last_day_kwh)} am Tag der letzten Meldung,{" "}
              {time(item.last_read_at)} (Zähler: {formatKwh(item.last_energy_kwh)}
              )
            </p>
          )}
        </div>
        {!confirming && (
          <Button
            variant="ghost"
            size="icon-sm"
            aria-label={`Verbraucher „${item.name}“ löschen`}
            onClick={() => setConfirming(true)}
          >
            <Trash2 aria-hidden="true" />
          </Button>
        )}
      </div>
      {confirming && (
        <div className="flex flex-wrap items-center gap-2">
          <span>
            Löscht auch alle seine Zählerstände. Sendet das Gerät weiter, wird
            er neu angelegt.
          </span>
          <Button
            variant="destructive"
            size="sm"
            disabled={remove.isPending}
            onClick={() => remove.mutate(item.id)}
          >
            Löschen
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={() => setConfirming(false)}
          >
            Abbrechen
          </Button>
        </div>
      )}
      {remove.isError && (
        <p role="alert" className="text-destructive">
          {errorMessage(remove.error)}
        </p>
      )}
    </li>
  )
}

// what devices measure besides the meters of the house; nothing without any
function Consumers({ systemId }: { systemId: string }) {
  const { data: consumers, error } = useConsumers(systemId)
  if (error)
    return (
      <p role="alert" className="text-destructive">
        {errorMessage(error)}
      </p>
    )
  if (!consumers?.length) return null
  return (
    <div>
      <h4 className="font-medium">Einzelne Verbraucher</h4>
      <ul className="divide-y border-y">
        {consumers.map((item) => (
          <ConsumerRow key={item.id} systemId={systemId} item={item} />
        ))}
      </ul>
    </div>
  )
}

const MAX_KEYS = 10 // as in the API

// keys for devices that send meter readings by themselves
export function DeviceAccess({
  systemId,
  onDone,
}: {
  systemId: string
  onDone: () => void
}) {
  const { data: keys, isPending, error } = useDeviceKeys(systemId)
  const create = useCreateDeviceKey(systemId)
  const [name, setName] = useState("")
  const [submitted, setSubmitted] = useState(false)
  const failed = error ?? create.error
  // not any more once it is deleted
  const created = keys?.find((key) => key.id === create.data?.id)

  function submit(event: SubmitEvent) {
    event.preventDefault()
    setSubmitted(true)
    if (name.trim() === "") return
    create.mutate(name.trim(), {
      onSuccess: () => {
        setName("")
        setSubmitted(false)
      },
    })
  }

  return (
    <div className="space-y-3 rounded-lg border bg-muted/40 p-3">
      <div>
        <h4 className="font-medium">Geräte anbinden</h4>
        <p className="text-muted-foreground">
          Mit einem Schlüssel kann ein Gerät oder Skript Zählerstände selbst
          senden. Er gilt nur für diese Anlage und kann nur Zählerstände
          hinzufügen und die letzten abfragen. Gib jedem Gerät einen eigenen.
        </p>
      </div>
      {isPending && <p className="text-muted-foreground">Lade …</p>}
      {created && create.data && (
        <div className="space-y-2">
          <p className="font-medium">
            Kopiere den Schlüssel für „{created.name}“ jetzt, er wird nur dieses
            eine Mal angezeigt.
          </p>
          <Value key={create.data.key} label="Schlüssel" value={create.data.key} />
          <Value label="Adresse für Zähler" value={deviceUrl()} />
          <Value
            label="Adresse für einzelne Verbraucher, z. B. Messsteckdosen"
            value={consumerUrl()}
          />
        </div>
      )}
      {keys && keys.length > 0 && (
        <ul className="divide-y border-y">
          {keys.map((item) => (
            <KeyRow key={item.id} systemId={systemId} item={item} />
          ))}
        </ul>
      )}
      {keys && keys.length < MAX_KEYS && (
        <form onSubmit={submit} noValidate className="space-y-3">
          <Field
            label="Name des neuen Geräts"
            value={name}
            maxLength={100}
            autoComplete="off"
            placeholder="z. B. ESP32 am Stromzähler"
            error={
              submitted && name.trim() === ""
                ? "Bitte gib einen Namen ein."
                : undefined
            }
            onValue={setName}
          />
          <Button type="submit" size="sm" disabled={create.isPending}>
            <KeyRound aria-hidden="true" /> Schlüssel erstellen
          </Button>
        </form>
      )}
      {failed && (
        <p role="alert" className="text-destructive">
          {errorMessage(failed)}
        </p>
      )}
      <Consumers systemId={systemId} />
      <Button variant="outline" size="sm" onClick={onDone}>
        Schließen
      </Button>
    </div>
  )
}
