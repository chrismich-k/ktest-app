import { useLocation } from '@tanstack/react-router'
import { buttonVariants } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { displayName, loginUrl, useMe } from '@/lib/api'

export function MeineAnlage() {
  const { data: user, isPending, isError, error } = useMe()
  const location = useLocation()

  if (isPending) return <p className="text-muted-foreground">Lade …</p>
  if (isError) return <p className="text-destructive">Fehler: {error.message}</p>

  if (!user) {
    return (
      <Card className="max-w-md">
        <CardHeader>
          <CardTitle>Bitte melde dich an</CardTitle>
          <CardDescription>
            Die Daten deiner PV-Anlage siehst und pflegst nur du.
          </CardDescription>
        </CardHeader>
        <CardFooter>
          <a href={loginUrl(location.href)} className={buttonVariants()}>
            Anmelden oder registrieren
          </a>
        </CardFooter>
      </Card>
    )
  }

  return (
    <Card className="max-w-md">
      <CardHeader>
        <CardTitle>Meine Anlage</CardTitle>
        <CardDescription>Angemeldet als {displayName(user)}</CardDescription>
      </CardHeader>
      <CardContent>
        <p>Hier kannst du bald die Daten deiner PV-Anlage pflegen.</p>
      </CardContent>
    </Card>
  )
}
