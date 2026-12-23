import { Download } from "lucide-react"
import { Button } from "@/components/ui/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import { errorMessage, useExport } from "@/lib/api"

function save({ file, name }: { file: Blob; name: string }) {
  const url = URL.createObjectURL(file)
  const link = document.createElement("a")
  link.href = url
  link.download = name
  link.click()
  // not at once: some browsers only start reading the file after the click
  setTimeout(() => URL.revokeObjectURL(url), 60_000)
}

export function YourData() {
  const download = useExport()
  return (
    <Card>
      <CardHeader>
        <CardTitle>Deine Daten</CardTitle>
        <CardDescription>
          Alles, was zu deinem Konto gespeichert ist, als ZIP-Datei: deine
          Anlagen und Zählerstände als JSON, die Zählerstände auch als CSV.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-2">
        <Button
          variant="outline"
          size="sm"
          disabled={download.isPending}
          onClick={() => download.mutate(undefined, { onSuccess: save })}
        >
          <Download aria-hidden="true" />
          {download.isPending ? "Wird erstellt …" : "Daten herunterladen"}
        </Button>
        {download.isError && (
          <p role="alert" className="text-sm text-destructive">
            {errorMessage(download.error)}
          </p>
        )}
      </CardContent>
    </Card>
  )
}
