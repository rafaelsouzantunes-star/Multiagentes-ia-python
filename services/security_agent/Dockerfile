# syntax=docker/dockerfile:1
# Especialista em Segurança da Informação — build a partir da raiz do repositório:
#   docker build -f services/security_agent/Dockerfile .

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
    uv sync --frozen --no-dev --no-install-workspace --package security-agent

COPY packages/agents_common packages/agents_common
COPY services/security_agent services/security_agent
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-editable --package security-agent

# ---------------------------------------------------------------- runtime
FROM python:3.12-slim
RUN useradd --create-home --uid 10001 app
WORKDIR /app
COPY --from=builder --chown=app:app /app/.venv /app/.venv
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1
USER app
EXPOSE 8001
HEALTHCHECK --interval=10s --timeout=3s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8001/health', timeout=2).status == 200 else 1)"
CMD ["uvicorn", "security_agent.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8001", "--no-access-log"]
