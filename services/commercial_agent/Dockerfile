# syntax=docker/dockerfile:1
# Especialista Comercial — build a partir da raiz do repositório:
#   docker build -f services/commercial_agent/Dockerfile .
# O catálogo fica em /app/data/catalogo.yaml (montado como volume no Compose).

# ---------------------------------------------------------------- build (uv)
FROM python:3.12-slim AS builder
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app

COPY pyproject.toml uv.lock ./
COPY packages/agents_common/pyproject.toml packages/agents_common/
COPY services/orchestrator/pyproject.toml services/orchestrator/
COPY services/security_agent/pyproject.toml services/security_agent/
COPY services/commercial_agent/pyproject.toml services/commercial_agent/
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-install-workspace --package commercial-agent

COPY packages/agents_common packages/agents_common
COPY services/commercial_agent services/commercial_agent
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-editable --package commercial-agent

# ---------------------------------------------------------------- runtime
FROM python:3.12-slim
RUN useradd --create-home --uid 10001 app
WORKDIR /app
COPY --from=builder --chown=app:app /app/.venv /app/.venv
# Catálogo de exemplo embutido; no Compose é substituído pelo volume ./services/commercial_agent/data.
COPY --chown=app:app services/commercial_agent/data /app/data
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1 CATALOG_PATH=/app/data/catalogo.yaml
USER app
EXPOSE 8002
HEALTHCHECK --interval=10s --timeout=3s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8002/health', timeout=2).status == 200 else 1)"
CMD ["uvicorn", "commercial_agent.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8002", "--no-access-log"]
