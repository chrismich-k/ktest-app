import { useLocation } from '@tanstack/react-router'
import { buttonVariants } from '@/components/ui/button'
import { displayName, loginUrl, logoutUrl, useMe } from '@/lib/api'

// login button, or the user's name and a logout button
export function Account() {
  const { data: user, isPending, isError } = useMe()
  const location = useLocation()
  if (isPending || isError) return null
  if (!user) {
    return (
      <a href={loginUrl(location.pathname)} className={buttonVariants({ size: 'sm' })}>
        Anmelden
      </a>
    )
  }
  return (
    <div className="flex items-center gap-3">
      <span className="text-sm text-muted-foreground">{displayName(user)}</span>
      <a href={logoutUrl} className={buttonVariants({ size: 'sm', variant: 'outline' })}>
        Abmelden
      </a>
    </div>
  )
}
