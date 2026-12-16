FROM python:3.13-slim-trixie AS builder
WORKDIR /app
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY src/ ./src/
RUN uv sync --frozen --no-dev

FROM python:3.13-slim-trixie
# pip is not needed at runtime (the venv comes from uv) and vendors outdated
# libraries that scanners flag
RUN python -m pip uninstall --yes --root-user-action=ignore pip
WORKDIR /app
COPY --from=builder /app/.venv ./.venv
COPY --from=builder /app/src ./src
COPY pyproject.toml ./
ENV PATH="/app/.venv/bin:$PATH"

# runs as an unprivileged user (like the api and dataware). Run pods get
# DAGSTER_HOME=/opt/dagster/dagster_home with dagster.yaml mounted into it;
# Dagster's telemetry, if enabled, writes logs/ and .telemetry/ there and
# fails the run if it can't. HOME points at /tmp for library caches
# (nobody's home doesn't exist); temporary files go to /tmp as well.
RUN mkdir -p /opt/dagster/dagster_home \
    && chown nobody:nogroup /opt/dagster/dagster_home
ENV HOME=/tmp
USER nobody

EXPOSE 4266
CMD ["dagster", "api", "grpc", "-m", "ktest.entsoe.definitions", "-p", "4266", "-h", "0.0.0.0"]
