# syntax=docker/dockerfile:1
# Imagem única para o Render Free — build a partir da raiz do repositório:
#   docker build -f deploy/render/Dockerfile -t multiagentes/render .
#
# Serviços Free do Render não recebem tráfego de rede privada, então o conjunto roda em um só
# Web Service: nginx (porta pública $PORT) + 3 agentes, cada um no seu processo e na sua porta
# em 127.0.0.1, conversando por A2A. Os Dockerfiles por serviço continuam valendo para o Compose.

# ---------------------------------------------------------------- chat web
FROM node:22-alpine AS web
WORKDIR /web
COPY apps/chat-web/package.json apps/chat-web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY apps/chat-web/ ./
RUN npm run build

# ---------------------------------------------------------------- agentes (uv)
FROM python:3.12-slim AS builder
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY pyproject.toml uv.lock ./
COPY packages/agents_common/pyproject.toml packages/agents_common/
COPY services/orchestrator/pyproject.toml services/orchestrator/
COPY services/security_agent/pyproject.toml services/security_agent/
COPY services/commercial_agent/pyproject.toml services/commercial_agent/
RUN uv sync --frozen --no-dev --no-install-workspace --all-packages
COPY packages/ packages/
COPY services/ services/
RUN uv sync --frozen --no-dev --no-editable --all-packages

# ---------------------------------------------------------------- runtime
FROM python:3.12-slim
# A imagem slim vem sem o bytecode da stdlib; sem isto cada processo a recompila ao iniciar.
RUN python -m compileall -q -x 'test|idlelib|lib2to3' /usr/local/lib/python3.12
RUN apt-get update \
    && apt-get install -y --no-install-recommends nginx-light gettext-base \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 10001 app
WORKDIR /app
COPY --from=builder --chown=app:app /app/.venv /app/.venv
COPY --chown=app:app services/commercial_agent/data /app/data
COPY --from=web --chown=app:app /web/dist /app/web
COPY apps/chat-web/nginx/default.conf.template /app/nginx/default.conf.template
COPY apps/chat-web/nginx/security-headers.conf /etc/nginx/snippets/security-headers.conf
COPY deploy/render/nginx.conf /app/nginx/nginx.conf
COPY deploy/render/start.sh /app/start.sh
# O template do chat web serve /usr/share/nginx/html.
RUN rm -rf /usr/share/nginx/html && ln -s /app/web /usr/share/nginx/html && chown app:app /app/web
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1 PORT=10000 \
    CATALOG_PATH=/app/data/catalogo.yaml
# Prazos folgados para 0,1 CPU, sempre abaixo dos 60 s que o chat web espera. O gpt-6-luna não
# aceita temperature: vazio evita a tentativa recusada na primeira chamada de cada agente.
ENV OPENAI_TEMPERATURE="" OPENAI_TIMEOUT_SECONDS=40 A2A_TIMEOUT_SECONDS=40 \
    REQUEST_DEADLINE_SECONDS=55
USER app
EXPOSE 10000
CMD ["bash", "/app/start.sh"]
