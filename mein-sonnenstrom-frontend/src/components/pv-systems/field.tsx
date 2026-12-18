import { useId, type ComponentProps } from "react"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"

type Props = Omit<ComponentProps<typeof Input>, "id" | "onChange"> & {
  label: string
  hint?: string
  error?: string
  onValue: (value: string) => void
}

// labelled input with a hint, or the error instead of it
export function Field({ label, hint, error, onValue, ...props }: Props) {
  const id = useId()
  const note = error ?? hint
  return (
    <div className="space-y-1.5">
      <Label htmlFor={id}>{label}</Label>
      <Input
        id={id}
        aria-invalid={error !== undefined}
        aria-describedby={note ? `${id}-note` : undefined}
        onChange={(event) => onValue(event.target.value)}
        {...props}
      />
      {note && (
        <p
          id={`${id}-note`}
          className={error ? "text-xs text-destructive" : "text-xs text-muted-foreground"}
        >
          {note}
        </p>
      )}
    </div>
  )
}
