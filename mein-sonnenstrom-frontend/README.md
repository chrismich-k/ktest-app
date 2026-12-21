# meinSonnenstrom frontend

React SPA of meinSonnenstrom (Vite, TanStack Router and Query, Tailwind,
shadcn/ui), set up like `../frontend`. Users log in to maintain the data of
their PV systems (`src/components/pv-systems/`, page "Meine Anlage") and
can take over data from the Marktstammdatenregister, which is then compared
with their own (`src/lib/mastr.ts`). They can also enter or import the states
of their production and feed-in meters (`src/lib/meter-readings.ts`), from
which the page calculates production and self-consumption.

The location of a PV system follows from its postcode and, if that covers
several, the municipality; own coordinates are rounded to about 1 km before
they are sent (`parseCoordinates` in `src/lib/format.ts`).

The weather forecast comes from Open-Meteo by way of the API; its license (CC
BY 4.0) requires the note below it. The API also calculates the expected
energy and compares it with the metered one.

A device can send readings itself with a key created on the page (see
"Devices" in `../mein-sonnenstrom-api/README.md`).

## Legal texts

`/impressum` and `/datenschutz` show the Markdown files `/legal/impressum.md`
and `/legal/datenschutz.md`. The repository only holds placeholders
(`public/legal/`); a deployment mounts the operator's texts over that
directory, e.g. from a ConfigMap, so they change without a new image. nginx
serves them as `text/markdown`, revalidated on every request, and answers
404 for a missing file instead of falling back to `index.html`.
react-markdown renders them without raw HTML and loads only with these
pages.

## Login

The login belongs to the app's oauth2-proxy on the same host, not to this
code: the SPA only links to `/oauth2/start?rd=<path>` (login or
registration at Keycloak) and `/oauth2/sign_out` (logout), and asks
`GET /api/me` who is logged in (401: nobody). The session is an httpOnly
cookie, so no token ever reaches the browser's JavaScript.

## Commands

- `npm run dev`: Vite dev server; proxies `/api` to `localhost:8001`
  (`../mein-sonnenstrom-api`); without oauth2-proxy `/api/me` answers 401,
  so the pages show the logged-out state
- `npm run build`: `tsc -b` then `vite build` into `dist/`
- `npm run lint`: ESLint
