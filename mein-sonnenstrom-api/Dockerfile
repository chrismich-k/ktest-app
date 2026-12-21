FROM python:3.13-slim AS builder
WORKDIR /app
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY src/ ./src/
RUN uv sync --frozen --no-dev --no-editable

FROM python:3.13-slim
WORKDIR /app
COPY --from=builder /app/.venv ./.venv
ENV PATH="/app/.venv/bin:$PATH"

# runs as an unprivileged user; all MEIN_SONNENSTROM_API_* env vars come
# from the deployment
USER nobody
EXPOSE 8000
# no access log: its lines carry the client's IP address (privacy policy:
# no access logs are kept); errors are still logged
CMD ["uvicorn", "mein_sonnenstrom.api.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*", "--no-access-log"]
