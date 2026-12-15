FROM python:3.11-slim AS builder
WORKDIR /app
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/
ENV PATH="/app/.venv/bin:$PATH"

# dev group included here: `dg` (dagster-dg-cli) is needed below to prepare
# the dbt manifest; it is pruned again before the venv is copied over.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project

COPY src/ ./src/
COPY dbt/ ./dbt/
COPY .env.example ./
RUN uv sync --frozen

# Prepare the dbt project state (dbt deps + dbt parse -> manifest) into
# src/ktest/dataware/defs/.local_defs_state/. This needs no database
# connection, only valid-looking DATAWARE_* values, which .env.example
# provides; `dbt deps` needs network access to hub.getdbt.com.
RUN set -a && . ./.env.example && set +a \
    && dg utils refresh-defs-state

RUN uv sync --frozen --no-dev

FROM python:3.11-slim
WORKDIR /app
COPY --from=builder /app/.venv ./.venv
COPY --from=builder /app/src ./src
COPY --from=builder /app/dbt ./dbt
COPY pyproject.toml ./
ENV PATH="/app/.venv/bin:$PATH"

# runs as an unprivileged user (like the api), so everything it writes to
# must belong to it:
# - dbt writes its run artifacts into dbt/target and dbt/logs
# - run pods get DAGSTER_HOME=/opt/dagster/dagster_home with dagster.yaml
#   mounted into it; Dagster's telemetry writes logs/ and .telemetry/ there
#   and fails the run if it can't
# HOME points at /tmp for library caches (nobody's home doesn't exist), and
# without usage stats dbt doesn't write a .user.yml next to profiles.yml.
RUN mkdir -p dbt/target dbt/logs /opt/dagster/dagster_home \
    && chown -R nobody:nogroup dbt/target dbt/logs /opt/dagster/dagster_home
ENV HOME=/tmp \
    DBT_SEND_ANONYMOUS_USAGE_STATS=false
USER nobody

EXPOSE 4266
CMD ["dagster", "api", "grpc", "-m", "ktest.dataware.definitions", "-p", "4266", "-h", "0.0.0.0"]
