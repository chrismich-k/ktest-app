# ktest-app

Application code of **ktest**, a Kubernetes/GitOps test bed built around
German energy market data (balancing costs, SMARD, Trading Hub Europe,
ENTSO-E, ENTSOG, GIE, MaStR and more).

Every component is built into its own container image and deployed by
Argo CD. The generic Kustomize bases live in the separate `ktest-gitops`
repository.

## Components

| Path | What it is |
|---|---|
| [`frontend/`](frontend/) | React SPA (Vite, TanStack Router, shadcn/ui, Recharts); UI in German |
| [`api/`](api/) | FastAPI service under `/api`, reads the dbt `api_*` views via Trino |
| [`dagster/dataware/`](dagster/dataware/) | Dagster code location running the dbt project on Trino, plus weekly Iceberg maintenance |
| [`dagster/<source>/`](dagster/) | One Dagster code location per data source (`smard`, `tradinghub_eu`, `entsoe`, `entsog`, `gie`, `mastr`, `bkg`, `osm`), importing raw data into Iceberg |

```
data sources ──▶ Dagster import code locations ──▶ Iceberg (raw)
                                                       │
                                     dbt on Trino (dataware) ──▶ api_* views ──▶ API ──▶ frontend
```

## Local development

Each component is self-contained; see its own README for details.

```sh
# frontend
cd frontend && npm install && npm run dev      # proxies /api to localhost:8000

# api
cd api && uv sync && cp .env.example .env
uv run --env-file .env uvicorn ktest.api.main:app --reload --port 8000

# a Dagster code location
cd dagster/smard && uv sync && cp .env.example .env
uv run dg dev
```

All runtime configuration comes from environment variables with a
per-component prefix (`API_*`, `SMARD_*`, …). They are required and have
no defaults; `.env.example` in each component lists them.

## Images and releases

- Images are published to `ghcr.io/chrismich-k/ktest-app[/<component>]`
  with the tags `latest` and `sha-<short>`. A push to `main` builds the
  changed components and rolls them out to staging.
- Changes go through pull requests with
  [Conventional Commit](https://www.conventionalcommits.org/) titles.
  The PR checks lint, type-check and build only the changed components.
- [release-please](https://github.com/googleapis/release-please) versions
  every component separately (one `CHANGELOG.md` per component directory).

## License

[Apache License 2.0](LICENSE)
