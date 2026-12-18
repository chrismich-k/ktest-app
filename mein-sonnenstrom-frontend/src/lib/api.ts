// Client for the meinSonnenstrom API (mein-sonnenstrom-api/), served under
// /api, and the login of the app's oauth2-proxy, served under /oauth2.
//
// The session is an httpOnly cookie of oauth2-proxy: this code never sees
// a token. /api/me... answers 401 when nobody is logged in.

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

export type User = {
  sub: string
  username: string | null
  email: string | null
  name: string | null
}

// areas of a PV system with the same tilt and azimuth
export type PvArray = {
  id: string
  name: string
  peak_power_kwp: number
  tilt_deg: number | null // 0 = horizontal, 90 = vertical
  azimuth_deg: number | null // 0 = north, 90 = east, 180 = south
}

export type PvSystem = {
  id: string
  name: string
  postal_code: string | null
  commissioned_on: string | null // yyyy-mm-dd
  inverter_power_kw: number | null
  arrays: PvArray[]
  gross_power_kwp: number // all modules
  net_power_kw: number | null // the smaller of modules and inverters
}

// arrays without an ID are added, existing ones missing here are deleted
export type PvSystemInput = Pick<
  PvSystem,
  "name" | "postal_code" | "commissioned_on" | "inverter_power_kw"
> & { arrays: (Omit<PvArray, "id"> & { id?: string })[] }

export class ApiError extends Error {
  status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function request<T>(
  path: string,
  method = "GET",
  body?: unknown,
): Promise<T> {
  const response = await fetch(path, {
    method,
    headers: body === undefined ? {} : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  })
  if (!response.ok) {
    // detail is a string, or a list of objects for invalid input (422)
    const detail = (await response.json().catch(() => null))?.detail
    throw new ApiError(
      response.status,
      typeof detail === "string"
        ? detail
        : `${response.status} ${response.statusText}`,
    )
  }
  return (response.status === 204 ? undefined : await response.json()) as T
}

// the logged-in user, or null when nobody is logged in
export async function fetchMe(): Promise<User | null> {
  try {
    return await request<User>("/api/me")
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) return null
    throw error
  }
}

export function useMe() {
  return useQuery({ queryKey: ["me"], queryFn: fetchMe, retry: false })
}

const pvSystems = "/api/me/pv-systems"

export function usePvSystems() {
  return useQuery({
    queryKey: ["pv-systems"],
    queryFn: () => request<PvSystem[]>(pvSystems),
  })
}

function useRefreshPvSystems() {
  const queryClient = useQueryClient()
  return {
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["pv-systems"] }),
  }
}

// creates a PV system, or changes the one with this ID
export function useSavePvSystem(id?: string) {
  return useMutation({
    mutationFn: (input: PvSystemInput) =>
      id === undefined
        ? request<PvSystem>(pvSystems, "POST", input)
        : request<PvSystem>(`${pvSystems}/${id}`, "PUT", input),
    ...useRefreshPvSystems(),
  })
}

export function useDeletePvSystem(id: string) {
  return useMutation({
    mutationFn: () => request<void>(`${pvSystems}/${id}`, "DELETE"),
    ...useRefreshPvSystems(),
  })
}

// full page navigations, not fetches: they redirect to Keycloak and back.
// returnTo must be a path on this host (oauth2-proxy rejects others).
export const loginUrl = (returnTo: string) =>
  `/oauth2/start?rd=${encodeURIComponent(returnTo)}`

// oauth2-proxy also ends the Keycloak session (backend logout)
export const logoutUrl = `/oauth2/sign_out?rd=${encodeURIComponent("/")}`

// for the user: the API's own messages are English
export function errorMessage(error: Error) {
  if (error instanceof ApiError) {
    if (error.status === 401)
      return "Deine Sitzung ist abgelaufen. Bitte melde dich neu an."
    if (error.status === 404)
      return "Diese Anlage gibt es nicht mehr. Bitte lade die Seite neu."
    if (error.status === 409)
      return "Du hast die maximale Anzahl an Anlagen erreicht."
    if (error.status === 422) return "Die Angaben sind ungültig."
  }
  return "Das hat nicht geklappt. Bitte versuche es später noch einmal."
}

export const displayName = (user: User) =>
  user.name ?? user.username ?? user.email ?? "Unbekannt"
