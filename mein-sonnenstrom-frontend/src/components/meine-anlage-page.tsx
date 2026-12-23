import { useLocation } from '@tanstack/react-router'
import { buttonVariants } from '@/components/ui/button'
import {
  Card,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { PvSystemList } from '@/components/pv-systems/pv-system-list'
import { YourData } from '@/components/your-data'
import { errorMessage, loginUrl, useMe } from '@/lib/api'

export function MeineAnlage() {
  const { data: user, isPending, isError, error } = useMe()
  const location = useLocation()

  if (isPending) return <p className="text-muted-foreground">Lade …</p>
  if (isError) return <p className="text-destructive">{errorMessage(error)}</p>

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
          <a href={loginUrl(location.pathname)} className={buttonVariants()}>
            Anmelden oder registrieren
          </a>
        </CardFooter>
      </Card>
    )
  }

  return (
    <div className="max-w-2xl space-y-4">
      <h1 className="text-2xl font-bold">Meine Anlage</h1>
      <PvSystemList />
      <YourData />
    </div>
  )
}
