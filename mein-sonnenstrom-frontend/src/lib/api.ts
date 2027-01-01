// Client for the meinSonnenstrom API (mein-sonnenstrom-api/), served under
// /api, and the login of the app's oauth2-proxy, served under /oauth2.
//
// The session is an httpOnly cookie of oauth2-proxy: this code never sees
// a token. /api/me... answers 401 when nobody is logged in.

import {
  useMutation,
  keepPreviousData,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

export type User = {
  sub: string;
  username: string | null;
  email: string | null;
  name: string | null;
};

// areas of a PV system with the same tilt and azimuth
export type PvArray = {
  id: string;
  name: string;
  peak_power_kwp: number;
  tilt_deg: number | null; // 0 = horizontal, 90 = vertical
  azimuth_deg: number | null; // 0 = north, 90 = east, 180 = south
  mastr_number: string | null; // unit in the MaStR the modules belong to
};

// modules with the same direction, as far as the MaStR knows it
export type MastrArea = {
  azimuth_deg: number | null;
  tilt_min_deg: number | null;
  tilt_max_deg: number | null;
};

// public data of a solar unit in the Marktstammdatenregister (MaStR)
export type MastrUnit = {
  mastr_number: string;
  changed_on: string | null;
  operating_status: string | null;
  postal_code: string | null;
  commissioned_on: string | null;
  gross_power_kwp: number;
  net_power_kw: number | null;
  inverter_power_kw: number | null;
  module_count: number | null;
  areas: MastrArea[]; // at least one
  fetched_at: string;
};

// rounded to two decimals (about 1 km)
export type Location = {
  latitude: number;
  longitude: number;
  municipality: string | null; // null: the owner's own coordinates
  is_assumed: boolean; // the municipality still has to be chosen
};

export type Municipality = {
  municipality_key: string;
  municipality: string;
};

export type PvSystem = {
  id: string;
  name: string;
  postal_code: string | null;
  municipality_key: string | null;
  latitude: number | null; // only if entered by the owner
  longitude: number | null;
  location: Location | null; // what follows from the fields above
  commissioned_on: string | null; // yyyy-mm-dd
  inverter_power_kw: number | null;
  arrays: PvArray[];
  mastr_units: MastrUnit[]; // those the arrays are linked to
  gross_power_kwp: number; // all modules
  net_power_kw: number | null; // the smaller of modules and inverters
};

// arrays without an ID are added, existing ones missing here are deleted
export type PvSystemInput = Pick<
  PvSystem,
  | "name"
  | "postal_code"
  | "municipality_key"
  | "latitude"
  | "longitude"
  | "commissioned_on"
  | "inverter_power_kw"
> & { arrays: (Omit<PvArray, "id"> & { id?: string })[] };

// lets a device send meter readings; the key itself is only shown once
export type DeviceKey = {
  id: string;
  name: string;
  created_at: string;
  last_used_at: string | null;
};

export type Forecast = {
  updated_at: string | null; // null: not loaded yet
  days: {
    day: string; // yyyy-mm-dd
    irradiation_kwh_m2: number; // on a horizontal square metre
    temperature_min: number;
    temperature_max: number;
    energy_kwh: number | null; // expected; null without arrays
  }[];
  is_calibrated: boolean; // false: typical values, no meter readings
  typical_error: number | null; // share, for periods of up to five weeks
};

// metered and computed energy between readings of the production meter
export type Comparison = {
  is_calibrated: boolean;
  factor: number; // share of the rated power that arrives at the meter
  shading_deg: number; // below this elevation of the sun obstacles shade
  typical_error: number | null;
  periods: {
    start: string;
    end: string;
    metered_kwh: number;
    computed_kwh: number | null; // null: weather follows in a few days
    is_unusual: boolean;
    is_outage: boolean; // nothing metered, left out of the calibration
  }[];
};

// production: everything the PV system produced; feed_in: the part of it
// that went into the grid; grid_import: what the household took from there;
// battery_...: what went into the battery and came out of it
export type Meter =
  | "production"
  | "feed_in"
  | "grid_import"
  | "battery_charge"
  | "battery_discharge";

// state of a meter at a point in time
export type MeterReading = {
  id: string;
  meter: Meter;
  read_at: string;
  energy_kwh: number;
};

// read_at without an offset: German local time
export type MeterReadingInput = Omit<MeterReading, "id">;

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function send(
  path: string,
  method = "GET",
  body?: unknown,
): Promise<Response> {
  const response = await fetch(path, {
    method,
    headers: body === undefined ? {} : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!response.ok) {
    // detail is a string, or a list of objects for invalid input (422)
    const detail = (await response.json().catch(() => null))?.detail;
    throw new ApiError(
      response.status,
      typeof detail === "string"
        ? detail
        : `${response.status} ${response.statusText}`,
    );
  }
  return response;
}

async function request<T>(
  path: string,
  method?: string,
  body?: unknown,
): Promise<T> {
  const response = await send(path, method, body);
  return (response.status === 204 ? undefined : await response.json()) as T;
}

// the logged-in user, or null when nobody is logged in
export async function fetchMe(): Promise<User | null> {
  try {
    return await request<User>("/api/me");
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) return null;
    throw error;
  }
}

export function useMe() {
  return useQuery({ queryKey: ["me"], queryFn: fetchMe, retry: false });
}

const pvSystems = "/api/me/pv-systems";

export function usePvSystems() {
  return useQuery({
    queryKey: ["pv-systems"],
    queryFn: () => request<PvSystem[]>(pvSystems),
  });
}

function useRefreshPvSystems() {
  const queryClient = useQueryClient();
  return {
    onSuccess: () => {
      // the expected energy depends on the modules
      void queryClient.invalidateQueries({ queryKey: ["forecast"] });
      void queryClient.invalidateQueries({ queryKey: ["comparison"] });
      void queryClient.invalidateQueries({ queryKey: ["day-curve"] });
      return queryClient.invalidateQueries({ queryKey: ["pv-systems"] });
    },
  };
}

// creates a PV system, or changes the one with this ID
export function useSavePvSystem(id?: string) {
  return useMutation({
    mutationFn: (input: PvSystemInput) =>
      id === undefined
        ? request<PvSystem>(pvSystems, "POST", input)
        : request<PvSystem>(`${pvSystems}/${id}`, "PUT", input),
    ...useRefreshPvSystems(),
  });
}

export function useDeletePvSystem(id: string) {
  return useMutation({
    mutationFn: () => request<void>(`${pvSystems}/${id}`, "DELETE"),
    ...useRefreshPvSystems(),
  });
}

// all data of the user; the login stays
export function useDeleteAllData() {
  return useMutation({
    mutationFn: () => request<void>(pvSystems, "DELETE"),
    ...useRefreshPvSystems(),
  });
}

// those a postcode area covers, largest part first
export function useMunicipalities(postalCode: string) {
  return useQuery({
    queryKey: ["municipalities", postalCode],
    queryFn: () =>
      request<Municipality[]>(`/api/postal-codes/${postalCode}/municipalities`),
    enabled: /^[0-9]{5}$/.test(postalCode),
    staleTime: Infinity,
  });
}

// the location is part of the key: after a change the old weather is wrong
export function useForecast({ id, location }: PvSystem) {
  return useQuery({
    queryKey: ["forecast", id, location?.latitude, location?.longitude],
    queryFn: () => request<Forecast>(`${pvSystems}/${id}/forecast`),
    enabled: location !== null,
  });
}

// null as long as there is nothing to compare
export function useComparison({ id, location }: PvSystem) {
  return useQuery({
    queryKey: ["comparison", id, location?.latitude, location?.longitude],
    queryFn: () => request<Comparison | null>(`${pvSystems}/${id}/comparison`),
  });
}

// energy per hour of a day with readings from a device; null without such
// a day; a value is null where data is missing
export type DayCurve = {
  day: string;
  previous_day: string | null;
  next_day: string | null;
  first_day: string;
  last_day: string;
  has_battery: boolean;
  consumers: { id: string; name: string }[]; // all, the oldest first
  base_price_eur: number | null; // of the whole day
  hours: {
    start: string;
    metered_kwh: number | null;
    feed_in_kwh: number | null;
    grid_import_kwh: number | null;
    battery_charge_kwh: number | null;
    battery_discharge_kwh: number | null;
    consumers_kwh: Record<string, number | null>; // by their ID
    // where that came from, by the mix of the household in each hour; less
    // than the above where a meter's readings are missing
    consumers_sources: Record<
      string,
      { roof_kwh: number; battery_kwh: number; grid_kwh: number } | null
    >;
    energy_price_ct: number | null; // of a kWh from the grid
    feed_in_tariff_ct: number | null; // for a kWh fed in
    own_use_tariff_ct: number | null; // for a kWh produced, but not fed in
    computed_kwh: number | null; // with the weather that came
    forecast_kwh: number | null; // with the forecast of the day before
  }[];
};

// without a day the newest one, else the nearest one with readings
export function useDayCurve({ id, location }: PvSystem, day?: string) {
  return useQuery({
    queryKey: ["day-curve", id, day, location?.latitude, location?.longitude],
    queryFn: () =>
      request<DayCurve | null>(
        `${pvSystems}/${id}/day-curve${day ? `?day=${day}` : ""}`,
      ),
    placeholderData: keepPreviousData,
  });
}

// the same per day of a month or a year
export type Days = {
  has_battery: boolean;
  consumers: DayCurve["consumers"];
  until: string | null; // the newest day counts until then, if not complete
  days: ({ day: string; base_price_eur: number | null } & Omit<
    DayCurve["hours"][number],
    "start"
  >)[];
};

export type MonthCurve = Days & {
  month: string; // yyyy-mm
  months: string[]; // all with data
};

export type YearCurve = Days & {
  year: number;
  years: number[]; // all with data
  months: string[]; // yyyy-mm, those of this year with data
};

// without a month the newest one
export function useMonthCurve({ id, location }: PvSystem, month?: string) {
  return useQuery({
    // starts as that of the days: new readings change both
    queryKey: [
      "day-curve",
      id,
      "month",
      month,
      location?.latitude,
      location?.longitude,
    ],
    queryFn: () =>
      request<MonthCurve | null>(
        `${pvSystems}/${id}/month-curve${month ? `?month=${month}` : ""}`,
      ),
    placeholderData: keepPreviousData,
  });
}

// without a year the newest one
export function useYearCurve({ id, location }: PvSystem, year?: number) {
  return useQuery({
    // as that of the months
    queryKey: [
      "day-curve",
      id,
      "year",
      year,
      location?.latitude,
      location?.longitude,
    ],
    queryFn: () =>
      request<YearCurve | null>(
        `${pvSystems}/${id}/year-curve${year ? `?year=${year}` : ""}`,
      ),
    placeholderData: keepPreviousData,
  });
}

const meterReadings = (systemId: string) =>
  `${pvSystems}/${systemId}/meter-readings`;

// in the order of their times
export function useMeterReadings(systemId: string) {
  return useQuery({
    queryKey: ["meter-readings", systemId],
    queryFn: () => request<MeterReading[]>(meterReadings(systemId)),
  });
}

function useRefreshMeterReadings(systemId: string) {
  const queryClient = useQueryClient();
  return {
    onSuccess: () => {
      // both are calibrated with the readings
      void queryClient.invalidateQueries({ queryKey: ["forecast", systemId] });
      void queryClient.invalidateQueries({
        queryKey: ["comparison", systemId],
      });
      void queryClient.invalidateQueries({ queryKey: ["day-curve", systemId] });
      return queryClient.invalidateQueries({
        queryKey: ["meter-readings", systemId],
      });
    },
  };
}

// stores all readings or none; those already stored are skipped
// the API takes at most 20,000 at once, about 7 months of a device that
// sends every 15 minutes
const READINGS_PER_REQUEST = 20_000;

// If a later part fails, the earlier ones stay stored; importing the same
// file again skips them.
export function useAddMeterReadings(systemId: string) {
  return useMutation({
    mutationFn: async (readings: MeterReadingInput[]) => {
      for (let i = 0; i < readings.length; i += READINGS_PER_REQUEST)
        await request(meterReadings(systemId), "POST", {
          readings: readings.slice(i, i + READINGS_PER_REQUEST),
        });
    },
    ...useRefreshMeterReadings(systemId),
  });
}

export function useDeleteMeterReading(systemId: string) {
  return useMutation({
    mutationFn: (id: string) =>
      request<void>(`${meterReadings(systemId)}/${id}`, "DELETE"),
    ...useRefreshMeterReadings(systemId),
  });
}

// everything stored about the user, as a ZIP file for the browser to save
export function useExport() {
  return useMutation({
    mutationFn: async () => {
      const response = await send("/api/me/export");
      const name = /filename="([^"]+)"/.exec(
        response.headers.get("Content-Disposition") ?? "",
      )?.[1];
      return { file: await response.blob(), name: name ?? "export.zip" };
    },
  });
}

const deviceKeys = (systemId: string) =>
  `${pvSystems}/${systemId}/device-keys`;

export function useDeviceKeys(systemId: string) {
  return useQuery({
    queryKey: ["device-keys", systemId],
    queryFn: () => request<DeviceKey[]>(deviceKeys(systemId)),
  });
}

function useRefreshDeviceKeys(systemId: string) {
  const queryClient = useQueryClient();
  return {
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: ["device-keys", systemId] }),
  };
}

export function useCreateDeviceKey(systemId: string) {
  return useMutation({
    mutationFn: (name: string) =>
      request<{ id: string; key: string }>(deviceKeys(systemId), "POST", {
        name,
      }),
    ...useRefreshDeviceKeys(systemId),
  });
}

export function useDeleteDeviceKey(systemId: string) {
  return useMutation({
    mutationFn: (id: string) =>
      request<void>(`${deviceKeys(systemId)}/${id}`, "DELETE"),
    ...useRefreshDeviceKeys(systemId),
  });
}

export const deviceUrl = () =>
  `${window.location.origin}/api/device/meter-readings`;

export const consumerUrl = () =>
  `${window.location.origin}/api/device/consumer-readings`;

// something with a meter of its own, e.g. a metering plug
export type Consumer = {
  id: string;
  name: string; // as the device sends it
  last_read_at: string | null;
  last_energy_kwh: number | null;
  last_day_kwh: number | null; // null if readings are missing
};

const consumers = (systemId: string) => `${pvSystems}/${systemId}/consumers`;

export function useConsumers(systemId: string) {
  return useQuery({
    queryKey: ["consumers", systemId],
    queryFn: () => request<Consumer[]>(consumers(systemId)),
  });
}

export function useDeleteConsumer(systemId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) =>
      request<void>(`${consumers(systemId)}/${id}`, "DELETE"),
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: ["consumers", systemId] }),
  });
}

// what electricity from the grid costs, or what is paid for energy fed in;
// valid until the next one of its kind starts
export type PriceKind = "electricity-prices" | "feed-in-tariffs";

export type Price = {
  valid_from: string; // yyyy-mm-dd
  energy_price_ct: number; // per kWh
  base_price_eur_per_year?: number; // not of tariffs
  // only of tariffs: for energy produced, but not fed in
  own_use_price_ct?: number | null;
};

const pricesUrl = (systemId: string, kind: PriceKind) =>
  `${pvSystems}/${systemId}/${kind}`;

// in the order of their time
export function usePrices(systemId: string, kind: PriceKind) {
  return useQuery({
    queryKey: [kind, systemId],
    queryFn: () => request<Price[]>(pricesUrl(systemId, kind)),
  });
}

function useRefreshPrices(systemId: string, kind: PriceKind) {
  const queryClient = useQueryClient();
  return {
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["day-curve", systemId] });
      return queryClient.invalidateQueries({ queryKey: [kind, systemId] });
    },
  };
}

// adds a price, or changes the one that starts on the same day
export function useSavePrice(systemId: string, kind: PriceKind) {
  return useMutation({
    mutationFn: ({ valid_from, ...price }: Price) =>
      request<Price>(
        `${pricesUrl(systemId, kind)}/${valid_from}`,
        "PUT",
        price,
      ),
    ...useRefreshPrices(systemId, kind),
  });
}

export function useDeletePrice(systemId: string, kind: PriceKind) {
  return useMutation({
    mutationFn: (validFrom: string) =>
      request<void>(`${pricesUrl(systemId, kind)}/${validFrom}`, "DELETE"),
    ...useRefreshPrices(systemId, kind),
  });
}

export function priceErrorMessage(error: Error) {
  if (error instanceof ApiError) {
    if (error.status === 404)
      return "Diesen Eintrag gibt es nicht mehr. Bitte lade die Seite neu.";
    if (error.status === 409)
      return "Du hast die maximale Anzahl an Einträgen erreicht.";
  }
  return errorMessage(error);
}

export function meterReadingErrorMessage(error: Error) {
  if (error instanceof ApiError) {
    if (error.status === 404)
      return "Diesen Eintrag gibt es nicht mehr. Bitte lade die Seite neu.";
    if (error.status === 409)
      return "So viele Zählerstände können nicht gespeichert werden.";
    if (error.status === 422)
      return "Die Zählerstände passen nicht zu den schon gespeicherten. Bitte lade die Seite neu und prüfe sie.";
  }
  return errorMessage(error);
}

// asks the MaStR for a solar unit; the API caches it for an hour
export function useLookUpMastrUnit() {
  return useMutation({
    mutationFn: (number: string) =>
      request<MastrUnit>(`/api/me/mastr-units/${encodeURIComponent(number)}`),
    // PV systems linked to this unit show its data, too
    ...useRefreshPvSystems(),
  });
}

export function mastrErrorMessage(error: Error) {
  if (error instanceof ApiError) {
    if (error.status === 404)
      return "Zu dieser Nummer gibt es keine öffentlich sichtbare Solaranlage.";
    if (error.status === 429)
      return "Das waren zu viele Abfragen. Bitte versuche es in einer Stunde noch einmal.";
    if (error.status === 503)
      return "Das Marktstammdatenregister ist gerade nicht erreichbar. Du kannst die Daten auch von Hand eintragen.";
  }
  return errorMessage(error);
}

// full page navigations, not fetches: they redirect to Keycloak and back.
// returnTo must be a path on this host (oauth2-proxy rejects others).
export const loginUrl = (returnTo: string) =>
  `/oauth2/start?rd=${encodeURIComponent(returnTo)}`;

// oauth2-proxy also ends the Keycloak session (backend logout)
export const logoutUrl = `/oauth2/sign_out?rd=${encodeURIComponent("/")}`;

// ends the session first, then goes on to Keycloak, which asks for the
// password again and deletes the login
export const deleteLoginUrl = `/oauth2/sign_out?rd=${encodeURIComponent("/api/login-deletion")}`;

// for the user: the API's own messages are English
export function errorMessage(error: Error) {
  if (error instanceof ApiError) {
    if (error.status === 401)
      return "Deine Sitzung ist abgelaufen. Bitte melde dich neu an.";
    if (error.status === 404)
      return "Diese Anlage gibt es nicht mehr. Bitte lade die Seite neu.";
    if (error.status === 409)
      return "Du hast die maximale Anzahl an Anlagen erreicht.";
    if (error.status === 422) return "Die Angaben sind ungültig.";
  }
  return "Das hat nicht geklappt. Bitte versuche es später noch einmal.";
}

export const displayName = (user: User) =>
  user.name ?? user.username ?? user.email ?? "Unbekannt";
