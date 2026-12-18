// Client for the meinSonnenstrom API (mein-sonnenstrom-api/), served under
// /api, and the login of the app's oauth2-proxy, served under /oauth2.
//
// The session is an httpOnly cookie of oauth2-proxy: this code never sees
// a token. /api/me... answers 401 when nobody is logged in.

import { useQuery } from "@tanstack/react-query"

export type User = {
  sub: string
  username: string | null
  email: string | null
  name: string | null
}

// the logged-in user, or null when nobody is logged in
export async function fetchMe(): Promise<User | null> {
  const response = await fetch("/api/me")
  if (response.status === 401) return null
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    throw new Error(body?.detail ?? `${response.status} ${response.statusText}`)
  }
  return response.json() as Promise<User>
}

export function useMe() {
  return useQuery({ queryKey: ["me"], queryFn: fetchMe, retry: false })
}

// full page navigations, not fetches: they redirect to Keycloak and back.
// returnTo must be a path on this host (oauth2-proxy rejects others).
export const loginUrl = (returnTo: string) =>
  `/oauth2/start?rd=${encodeURIComponent(returnTo)}`

// oauth2-proxy also ends the Keycloak session (backend logout)
export const logoutUrl = `/oauth2/sign_out?rd=${encodeURIComponent("/")}`

export const displayName = (user: User) =>
  user.name ?? user.username ?? user.email ?? "Unbekannt"
