# syntax=docker/dockerfile:1
# Chat web (feature 002) — build a partir de apps/chat-web:
#   docker build -t multiagentes/chat-web apps/chat-web

# ---------------------------------------------------------------- build
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci --no-audit --no-fund
COPY . .
RUN npm run build

# ---------------------------------------------------------------- runtime (nginx não-root)
FROM nginxinc/nginx-unprivileged:alpine
ENV PORT=8080 \
    ORCHESTRATOR_URL=http://orchestrator:8000 \
    ORCHESTRATOR_API_KEY=""
COPY nginx/default.conf.template /etc/nginx/templates/default.conf.template
COPY nginx/security-headers.conf /etc/nginx/snippets/security-headers.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 8080
HEALTHCHECK --interval=10s --timeout=3s --start-period=5s --retries=3 \
    CMD wget -q -O /dev/null "http://127.0.0.1:${PORT}/healthz" || exit 1
