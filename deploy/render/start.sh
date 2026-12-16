#!/usr/bin/env bash
# Sobe os 3 agentes e o nginx no mesmo container. Se qualquer processo terminar, o container
# termina junto e o Render o reinicia.
set -euo pipefail

# As chaves A2A só circulam dentro deste container: sem valor definido, gera uma por inicialização.
new_key() { python -c "import secrets; print(secrets.token_urlsafe(32))"; }
security_key="${SECURITY_AGENT_API_KEY:-$(new_key)}"
commercial_key="${COMMERCIAL_AGENT_API_KEY:-$(new_key)}"
unset SECURITY_AGENT_API_KEY COMMERCIAL_AGENT_API_KEY

serve() { # módulo porta
    exec uvicorn "$1.main:create_app" --factory --host 127.0.0.1 --port "$2" --no-access-log
}

# O uvicorn só abre a porta depois do startup. Checagem em bash puro: com 0,1 CPU, abrir um
# Python por tentativa atrasaria os próprios agentes.
wait_healthy() { # porta
    for _ in $(seq 300); do
        if (exec 3<> "/dev/tcp/127.0.0.1/$1") 2>/dev/null; then return 0; fi
        sleep 1
    done
    echo "nada respondeu na porta $1" >&2
    return 1
}

trap 'kill $(jobs -p) 2>/dev/null || true' EXIT
trap 'exit 143' TERM INT

(
    export A2A_API_KEY="$security_key" SECURITY_AGENT_PUBLIC_BASE_URL=http://127.0.0.1:8001
    serve security_agent 8001
) &
(
    export A2A_API_KEY="$commercial_key" COMMERCIAL_AGENT_PUBLIC_BASE_URL=http://127.0.0.1:8002
    serve commercial_agent 8002
) &
# O Orquestrador descobre os especialistas ao iniciar; por isso espera por eles.
wait_healthy 8001
wait_healthy 8002
(
    export SECURITY_AGENT_API_KEY="$security_key" COMMERCIAL_AGENT_API_KEY="$commercial_key"
    export SPECIALIST_URLS=http://127.0.0.1:8001,http://127.0.0.1:8002
    export ORCHESTRATOR_PUBLIC_BASE_URL=http://127.0.0.1:8000
    serve orchestrator 8000
) &
wait_healthy 8000

# Commit publicado, conferido pela pipeline após o deploy.
echo "${RENDER_GIT_COMMIT:-local}" > /app/web/version.txt

# A porta pública só abre com tudo pronto.
export PORT ORCHESTRATOR_URL=http://127.0.0.1:8000 ORCHESTRATOR_API_KEY="${ORCHESTRATOR_API_KEY:-}"
# shellcheck disable=SC2016
envsubst '${PORT} ${ORCHESTRATOR_URL} ${ORCHESTRATOR_API_KEY}' \
    < /app/nginx/default.conf.template > /tmp/default.conf
nginx -e /dev/stderr -c /app/nginx/nginx.conf -g 'daemon off;' &

wait -n || true
echo "um dos processos terminou; encerrando o container" >&2
exit 1
