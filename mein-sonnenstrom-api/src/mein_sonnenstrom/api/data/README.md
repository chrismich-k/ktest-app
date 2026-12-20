# postal_code_areas.csv

Intersections of German postcode areas and municipalities, one row each:
`municipality_key` (AGS), `share` of the postcode area and centroid (WGS84).
Exported from `dim_plz_gemeinde` (`dagster/dataware`), release 2026.02 of the
postcode areas, municipalities as of 2026-01-01.

Not under this repository's license, but a database derived from
OpenStreetMap: [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/).

- Postcode areas: © [OpenStreetMap
  contributors](https://www.openstreetmap.org/copyright), ODbL 1.0
- Municipalities (VG250): © [BKG](https://www.bkg.bund.de) (2026), [CC BY
  4.0](https://creativecommons.org/licenses/by/4.0/), data changed
  (intersected with the postcode areas)

To update, export the table again (Trino), sorted by postcode:

```sql
SELECT
    plz AS postal_code,
    ags AS municipality_key,
    gemeinde_name AS municipality,
    round(share_of_plz, 4) AS share,
    round(centroid_lat, 4) AS latitude,
    round(centroid_lon, 4) AS longitude
FROM iceberg.dataware_marts.dim_plz_gemeinde
ORDER BY plz, share_of_plz DESC, ags
```
