import { useState, type SubmitEvent } from "react"
import { Download, Trash2, UserX } from "lucide-react"
import { Field } from "@/components/pv-systems/field"
import { Button, buttonVariants } from "@/components/ui/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import {
  deleteLoginUrl,
  errorMessage,
  useDeleteAllData,
  useExport,
  usePvSystems,
} from "@/lib/api"

function save({ file, name }: { file: Blob; name: string }) {
  const url = URL.createObjectURL(file)
  const link = document.createElement("a")
  link.href = url
  link.download = name
  link.click()
  // not at once: some browsers only start reading the file after the click
  setTimeout(() => URL.revokeObjectURL(url), 60_000)
}

// to be typed in: there is no way back
const CONFIRMATION = "löschen"

function DeleteForm({ onDone }: { onDone: (deleted: boolean) => void }) {
  const [text, setText] = useState("")
  const remove = useDeleteAllData()
  const isConfirmed = text.trim().toLowerCase() === CONFIRMATION

  function submit(event: SubmitEvent) {
    event.preventDefault()
    if (isConfirmed) remove.mutate(undefined, { onSuccess: () => onDone(true) })
  }

  return (
    <form
      onSubmit={submit}
      className="space-y-3 rounded-lg border bg-muted/40 p-3 text-sm"
    >
      <p>
        <strong>Alle deine Anlagen</strong> werden mit ihren Zählerständen und
        Geräteschlüsseln gelöscht. Das lässt sich nicht rückgängig machen. Lade
        deine Daten vorher herunter, wenn du sie behalten möchtest.
      </p>
      <p>
        Dein Login bleibt bestehen, du kannst ihn danach auch löschen. Aus den Sicherungen verschwinden die Daten
        nach etwa einem Monat.
      </p>
      <Field
        label={`Gib zur Bestätigung „${CONFIRMATION}“ ein`}
        value={text}
        autoComplete="off"
        autoCapitalize="none"
        autoFocus
        onValue={setText}
      />
      {remove.isError && (
        <p role="alert" className="text-destructive">
          {errorMessage(remove.error)}
        </p>
      )}
      <div className="flex flex-wrap gap-2">
        <Button
          type="submit"
          variant="destructive"
          size="sm"
          disabled={!isConfirmed || remove.isPending}
        >
          {remove.isPending ? "Löscht …" : "Alles endgültig löschen"}
        </Button>
        <Button
          type="button"
          variant="outline"
          size="sm"
          disabled={remove.isPending}
          onClick={() => onDone(false)}
        >
          Abbrechen
        </Button>
      </div>
    </form>
  )
}

export function YourData() {
  const download = useExport()
  const { data: systems } = usePvSystems()
  const [step, setStep] = useState<"deleting" | "deleted">()
  const hasData = systems !== undefined && systems.length > 0

  return (
    <Card>
      <CardHeader>
        <CardTitle>Deine Daten</CardTitle>
        <CardDescription>
          Alles, was zu deinem Konto gespeichert ist, als ZIP-Datei: deine
          Anlagen und Zählerstände als JSON, die Zählerstände auch als CSV.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        <div className="flex flex-wrap gap-2">
          <Button
            variant="outline"
            size="sm"
            disabled={download.isPending}
            onClick={() => download.mutate(undefined, { onSuccess: save })}
          >
            <Download aria-hidden="true" />
            {download.isPending ? "Wird erstellt …" : "Daten herunterladen"}
          </Button>
          {hasData && step !== "deleting" && (
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setStep("deleting")}
            >
              <Trash2 aria-hidden="true" /> Alle Daten löschen
            </Button>
          )}
        </div>
        {download.isError && (
          <p role="alert" className="text-sm text-destructive">
            {errorMessage(download.error)}
          </p>
        )}
        {step === "deleting" && (
          <DeleteForm
            onDone={(deleted) => setStep(deleted ? "deleted" : undefined)}
          />
        )}
        {step === "deleted" && !hasData && (
          <p role="status" className="text-sm">
            Deine Daten sind gelöscht.
          </p>
        )}
        {/* Only without data: Keycloak knows nothing about it, and nobody
            could delete it later. */}
        {systems?.length === 0 && (
          <div className="space-y-2 border-t pt-3 text-sm">
            <p>
              Du brauchst auch deinen Login nicht mehr? Du wirst abgemeldet,
              meldest dich zur Sicherheit noch einmal an und bestätigst dann
              das Löschen.
            </p>
            <a
              href={deleteLoginUrl}
              className={buttonVariants({ size: "sm", variant: "ghost" })}
            >
              <UserX aria-hidden="true" /> Login löschen
            </a>
          </div>
        )}
      </CardContent>
    </Card>
  )
}
