# syntax=docker/dockerfile:1
FROM ghcr.io/astral-sh/uv:0.13.9 AS uv-bin

FROM python:3.12-slim AS builder
COPY --from=uv-bin /uv /uvx /bin/
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy
WORKDIR /app

COPY pyproject.toml uv.lock README.md ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --extra agents --extra tracing --extra postgres --extra shared-agents --no-install-project

COPY src ./src
COPY scripts/backup_sqlite.py scripts/restore_sqlite.py ./scripts/
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --extra agents --extra tracing --extra postgres --extra shared-agents

FROM python:3.12-slim AS runtime
ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    YIELDOPS_INFERENCE_BACKEND=simulated
WORKDIR /app
RUN groupadd --system --gid 10001 yieldops \
    && useradd --system --uid 10001 --gid yieldops --home-dir /app yieldops \
    && mkdir -p /var/lib/yieldops \
    && chown yieldops:yieldops /var/lib/yieldops
COPY --from=builder --chown=yieldops:yieldops /app/.venv /app/.venv
COPY --from=builder --chown=yieldops:yieldops /app/src /app/src
COPY --from=builder --chown=yieldops:yieldops /app/scripts /app/scripts
USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"]
CMD ["uvicorn", "yieldops.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
