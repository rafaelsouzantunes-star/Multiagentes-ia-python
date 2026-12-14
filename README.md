# Atendimento Multiagente com A2A

Três APIs de agentes de IA (FastAPI + OpenAI `gpt-6-luna`) que atendem clientes de uma empresa
de software:

| Agente | Porta | Papel |
|--------|-------|-------|
| **Orquestrador** | 8000 | Ponto de entrada. Recebe `{nome, pergunta}`, classifica, responde suporte geral e dúvidas, ou delega aos especialistas e consolida a resposta. |
| **Especialista em Segurança** | 8001 | Proteção de dados, LGPD, controle de acesso, incidentes e conformidade. |
| **Especialista Comercial** | 8002 | Produtos, planos, preços e contratação — **somente** a partir do catálogo oficial (`services/commercial_agent/data/catalogo.yaml`). |

Os agentes se comunicam **exclusivamente via protocolo A2A v1.0** (JSON-RPC, Agent Cards em
`/.well-known/agent-card.json`, autenticação por `X-API-Key`).

```mermaid
flowchart LR
    U[Cliente] -->|POST /v1/atendimentos| O[Orquestrador :8000]
    O -->|GET Agent Card| S[Segurança :8001]
    O -->|GET Agent Card| C[Comercial :8002]
    O -->|A2A SendMessage| S
    O -->|A2A SendMessage| C
    O & S & C --> AI[(OpenAI gpt-6-luna)]
    C --- CAT[(catalogo.yaml)]
```

Documentação completa da feature: [`specs/001-multiagent-support-a2a`](specs/001-multiagent-support-a2a/)
(spec, plano, contratos OpenAPI/A2A, modelo de dados e [quickstart](specs/001-multiagent-support-a2a/quickstart.md)).

## Configuração

```bash
cp .env.example .env
```

Preencha no `.env`:

- `OPENAI_APIKEY` — chave da OpenAI (também aceita `OPENAI_API_KEY`).
- `SECURITY_AGENT_API_KEY` e `COMMERCIAL_AGENT_API_KEY` — chaves A2A entre Orquestrador e
  especialistas. Gere com `python -c "import secrets; print(secrets.token_urlsafe(32))"`.
- Opcional: `ORCHESTRATOR_API_KEY` passa a exigir `X-API-Key` nas chamadas ao Orquestrador.

As demais variáveis (timeouts, retentativas, prazos) estão documentadas no `.env.example`.

## Execução com Docker (recomendado)

```bash
docker compose --profile dev up --build -d   # perfil dev publica também 8001/8002
docker compose ps                            # aguarde os 3 serviços "healthy"
docker compose down                          # parar
```

Sem `--profile dev`, apenas o Orquestrador (8000) fica acessível de fora da rede interna.

## Execução sem Docker

Requer Python 3.12+ e [uv](https://docs.astral.sh/uv/). Em três terminais, a partir da raiz:

```bash
uv sync --all-packages
uv run uvicorn security_agent.main:create_app --factory --port 8001
uv run uvicorn commercial_agent.main:create_app --factory --port 8002
uv run uvicorn orchestrator.main:create_app --factory --port 8000
```

Os valores de execução local (`SPECIALIST_URLS=http://localhost:8001,...`, `CATALOG_PATH`) já
estão no `.env.example`.

## Uso

| Recurso | URL |
|---------|-----|
| Swagger do Orquestrador | http://localhost:8000/docs |
| Swagger do Especialista em Segurança | http://localhost:8001/docs |
| Swagger do Especialista Comercial | http://localhost:8002/docs |
| Especialistas descobertos | http://localhost:8000/v1/especialistas |
| Agent Cards | `http://localhost:800{0,1,2}/.well-known/agent-card.json` |
| Saúde / prontidão | `/health`, `/ready` em cada serviço |

```bash
curl -s -X POST http://localhost:8000/v1/atendimentos \
  -H "Content-Type: application/json" \
  -d '{"nome":"Maria","pergunta":"Os dados dos meus clientes são criptografados?"}'
```

A resposta traz `categoria`, `resposta`, `proximos_passos`, `status`
(`concluido`/`parcial`/`falha`) e `agentes` — quem participou do atendimento e em que estado.
Falhas de especialistas não viram erro HTTP: aparecem em `status` e `agentes[].estado`.

## Testes

```bash
make lint typecheck test                 # gates obrigatórios (Ruff, mypy --strict, pytest)
uv run pytest -m live                    # OpenAI real: acurácia do roteamento, ataques, preços
uv run pytest -m e2e                     # contra o Docker Compose em execução
uv run python tests/e2e/load_test.py     # 20 atendimentos simultâneos (p95)
```

Os testes padrão não chamam a OpenAI (LLM simulado) e sobem os três agentes em processo.
Resultados da última validação: [`quickstart-resultados.md`](specs/001-multiagent-support-a2a/quickstart-resultados.md).
