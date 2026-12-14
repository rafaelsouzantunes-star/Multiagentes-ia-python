# Implementation Plan: Atendimento Multiagente com Orquestrador e Especialistas (A2A)

**Branch**: `001-multiagent-support-a2a` | **Date**: 2026-12-10 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/001-multiagent-support-a2a/spec.md`

## Summary

Três serviços Python independentes, cada um uma API FastAPI com Swagger e um agente de IA
sobre a OpenAI (`gpt-6-luna`, configurável):

1. **Orquestrador** (`:8000`) — recebe `{nome, pergunta}` em `POST /v1/atendimentos`,
   classifica a pergunta com uma chamada estruturada ao LLM (que também já produz a resposta
   quando é suporte geral), delega via **A2A v1.0** (JSON-RPC, `SendMessage`) aos especialistas
   descobertos por **Agent Card**, consolida e devolve a `RespostaEstruturada`.
2. **Especialista em Segurança da Informação** (`:8001`) — servidor A2A com 4 skills.
3. **Especialista Comercial** (`:8002`) — servidor A2A com 3 skills, ancorado num catálogo
   comercial YAML curado (sem preços inventados).

Um pacote comum concentra cliente LLM, logging/correlação, erros RFC 9457 e utilitários A2A.
Tudo empacotado em containers e iniciado com `docker compose up`. Detalhes das decisões em
[research.md](research.md).

## Technical Context

**Language/Version**: Python 3.12

**Primary Dependencies**: FastAPI, Pydantic v2, pydantic-settings, Uvicorn, `a2a-sdk[fastapi]`
1.4.x (A2A v1.0), `openai` (async, Responses API + Structured Outputs), httpx, tenacity,
structlog, PyYAML

**Storage**: N/A (sem banco; registro de especialistas em memória; catálogo comercial em YAML)

**Testing**: pytest, pytest-asyncio, respx, schemathesis, jsonschema; `FakeLLMClient`;
marcador `live` para testes contra a OpenAI real

**Target Platform**: containers Linux (`python:3.12-slim`) via Docker Compose; desenvolvimento
em Windows/macOS/Linux

**Project Type**: web-service — 3 microsserviços em monorepo (uv workspace)

**Performance Goals**: p95 ≤ 10 s (resposta direta) e ≤ 20 s (com especialista); 20
atendimentos simultâneos (SC-003, SC-009)

**Constraints**: prazo máximo de 30 s por atendimento; sempre resposta estruturada (HTTP 200)
mesmo com especialista indisponível; nenhum dado pessoal ou segredo em logs; LLM nunca
chamado em entrada inválida

**Scale/Scope**: 3 serviços, ~7 skills, 1 endpoint de negócio; uso interno/departamental

Nenhum item permaneceu "NEEDS CLARIFICATION" — ver [research.md](research.md) R1–R16.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Princípio | Verificação | Status |
|-----------|-------------|--------|
| I. 1 Orquestrador + 2 Especialistas | Exatamente 3 serviços; especialistas com domínios disjuntos (segurança × comercial); só o Orquestrador recebe clientes e coordena; especialistas não se chamam | ✅ |
| II. REST + OpenAPI/Swagger | FastAPI com `/openapi.json` e `/docs` nos 3; schemas tipados; `/health` e `/ready`; erros RFC 9457; prefixo `/v1` | ✅ |
| III. Comunicação via A2A | A2A v1.0 JSON-RPC; Agent Card em `/.well-known/agent-card.json` nos 3 agentes; descoberta por card; ciclo de vida de tasks; timeout + retentativa + tratamento de falha; REST e A2A documentados | ✅ |
| IV. OpenAI centralizada | `LLMClient` único no pacote comum; modelo/chave/parâmetros por env; prompts em `prompts/*.md` versionados; timeout/retry 429/5xx; tokens registrados; saídas validadas por schema; testes com fake | ✅ (ver nota de modelo) |
| V. Testes primeiro | TDD por tarefa; unit + contrato REST (schemathesis) + contrato A2A (card + lifecycle) + e2e em processo + cenários de falha | ✅ |
| VI. Observabilidade | structlog JSON; `X-Correlation-ID` propagado por header e `metadata`; delegações, estados, latência e tokens logados; PII omitida | ✅ |
| VII. Segurança | segredos via env + `.env.example`; A2A autenticado por API key declarada no card; validação por schema; mitigação de prompt injection (R12) | ✅ |
| VIII. Simplicidade | sem filas/banco/cache; 1 comando (`docker compose up`); pacote comum sem lógica de negócio | ✅ |
| Stack | Python 3.12, FastAPI+Pydantic, a2a-sdk, openai, pytest, Ruff, mypy, lockfile `uv.lock`, Dockerfile por agente, Compose, docs pt-BR / código em inglês | ✅ |

**Nota de modelo**: a constituição cita `gpt-6-luna`; a spec cita `chatgpt-6-luna`. O
identificador vem de `OPENAI_MODEL` (padrão `gpt-6-luna`, confirmado em 2026-12-14 por chamada real à API — ver constituição 1.0.1), então não há violação de
desenho. Ação recomendada: emenda PATCH na constituição após confirmar o nome oficial.

**Resultado pré-pesquisa**: PASS. **Reavaliação pós-design (Phase 1)**: PASS — os contratos
gerados (OpenAPI, Agent Cards, perfil A2A) cobrem todos os MUST de II, III e VII; nenhuma
infraestrutura extra foi introduzida.

## Arquitetura

### Visão de componentes

```mermaid
flowchart LR
    U([Usuário / Canal da empresa]) -- "POST /v1/atendimentos<br/>{nome, pergunta}" --> ORQ

    subgraph net[Rede Docker interna]
        subgraph ORQ[orchestrator :8000]
            OAPI[API REST FastAPI<br/>/v1/atendimentos · /docs]
            SVC[AtendimentoService]
            ROUT[Router LLM<br/>RoutingDecision]
            REG[(SpecialistRegistry<br/>Agent Cards em memória)]
            A2AC[A2A Client<br/>timeout · retry · paralelo]
            OAPI --> SVC --> ROUT
            SVC --> A2AC
            ROUT -. skills .-> REG
            A2AC -. endpoint/auth .-> REG
        end

        subgraph SEC[security-agent :8001]
            SCARD[/.well-known/agent-card.json/]
            SA2A[A2A Server JSON-RPC<br/>/a2a/v1]
            SEXE[SecurityExecutor]
            SREST[REST /v1/consultas · /docs]
            SA2A --> SEXE
            SREST --> SEXE
        end

        subgraph COM[commercial-agent :8002]
            CCARD[/.well-known/agent-card.json/]
            CA2A[A2A Server JSON-RPC<br/>/a2a/v1]
            CEXE[CommercialExecutor]
            CREST[REST /v1/consultas · /docs]
            CAT[(catalogo.yaml)]
            CA2A --> CEXE
            CREST --> CEXE
            CEXE --> CAT
        end

        REG -- "GET agent-card" --> SCARD
        REG -- "GET agent-card" --> CCARD
        A2AC -- "SendMessage (A2A v1.0)<br/>X-API-Key · X-Correlation-ID" --> SA2A
        A2AC -- "SendMessage (A2A v1.0)" --> CA2A
    end

    ROUT & SVC --> OAI[(OpenAI API<br/>gpt-6-luna)]
    SEXE --> OAI
    CEXE --> OAI
```

### Fluxo principal (pergunta delegada a um especialista)

```mermaid
sequenceDiagram
    autonumber
    actor U as Usuário
    participant O as Orquestrador
    participant L as OpenAI
    participant R as Registro (Agent Cards)
    participant S as security-agent
    U->>O: POST /v1/atendimentos {nome, pergunta}
    O->>O: valida schema (422 se inválido, sem LLM)<br/>gera atendimento_id / correlation_id
    O->>R: skills disponíveis
    O->>L: classificar (instruções + skills + pergunta delimitada)
    L-->>O: RoutingDecision {categoria: seguranca_informacao, especialistas:[security-agent]}
    O->>S: A2A SendMessage (X-API-Key, A2A-Version: 1.0, X-Correlation-ID)
    S->>L: instruções do especialista + pergunta
    L-->>S: ResultadoEspecialista
    S-->>O: Task COMPLETED + artefato resposta-especialista
    O->>O: valida artefato, personaliza com nome, deriva status
    O-->>U: 200 RespostaEstruturada
```

- **Suporte geral / fora de escopo**: passos 5–6 já trazem `resposta_direta`; sem A2A
  (1 chamada LLM no total).
- **Pergunta múltipla**: delegações em paralelo; uma chamada LLM extra de **consolidação**
  combina os artefatos (tratados como dados) numa única resposta.
- **Especialista único bem-sucedido**: sem chamada de consolidação; o Orquestrador aplica
  um template de personalização (saudação com nome + resposta + próximos passos), mantendo
  p95 ≤ 20 s.

### Fluxo de falha

```mermaid
sequenceDiagram
    autonumber
    participant O as Orquestrador
    participant S as commercial-agent
    O->>S: SendMessage
    S--xO: timeout / conexão recusada
    O->>S: retentativa 1 (backoff)
    S--xO: falha
    O->>S: retentativa 2
    S--xO: falha
    O->>O: registro → indisponivel · agentes[].estado = INDISPONIVEL
    O-->>O: status = falha (ou parcial se houver outro COMPLETED)
    Note over O: HTTP 200 com mensagem amigável e próximos passos<br/>tudo dentro de REQUEST_DEADLINE_SECONDS (30 s)
```

### Arquitetura interna de cada serviço (camadas)

```text
api/          → rotas FastAPI, schemas de entrada/saída, handlers de erro (RFC 9457)
a2a/          → card builder, AgentExecutor (especialistas) | client + registry (orquestrador)
domain/       → serviço de negócio (AtendimentoService | SpecialistService), regras de status
prompts/      → instruções de sistema versionadas (.md)
config.py     → Settings (pydantic-settings, 12-factor)
main.py       → composição (app factory, injeção de LLMClient/registry)
```

Dependências apontam para dentro (`api`/`a2a` → `domain` → interfaces do pacote comum);
`domain` não importa SDKs de OpenAI nem A2A diretamente, o que permite testes com fakes.

## Contratos e protocolos

| Artefato | Descrição |
|----------|-----------|
| [contracts/orchestrator.openapi.yaml](contracts/orchestrator.openapi.yaml) | API pública do Orquestrador (`/v1/atendimentos`, `/v1/especialistas`, health/ready) |
| [contracts/specialist.openapi.yaml](contracts/specialist.openapi.yaml) | API comum dos especialistas (Agent Card, `/a2a/v1`, `/v1/consultas`, health/ready) |
| [contracts/a2a-protocol.md](contracts/a2a-protocol.md) | Perfil A2A v1.0: cabeçalhos, `SendMessage`, artefato, estados, retentativas, erros |
| [contracts/agent-card.schema.json](contracts/agent-card.schema.json) | JSON Schema do perfil de Agent Card exigido |
| `contracts/*.agent-card.json` | Agent Cards de referência dos 3 agentes |
| [data-model.md](data-model.md) | Entidades, enums, regras de validação, máquinas de estado, variáveis de ambiente |
| [quickstart.md](quickstart.md) | Roteiro de validação ponta a ponta e cenários de falha |

**Ponto a confirmar na implementação**: a serialização JSON exata do A2A v1.0 (ex.: nomes
de enums `TASK_STATE_COMPLETED`/`ROLE_USER` e forma dos `parts`) deve ser conferida contra os
tipos do `a2a-sdk` instalado; o contrato de testes A2A usará os tipos do SDK como fonte de
verdade e os exemplos deste diretório serão ajustados se divergirem.

## Project Structure

### Documentation (this feature)

```text
specs/001-multiagent-support-a2a/
├── spec.md
├── plan.md              # este arquivo
├── research.md          # Phase 0
├── data-model.md        # Phase 1
├── quickstart.md        # Phase 1
├── contracts/           # Phase 1
│   ├── orchestrator.openapi.yaml
│   ├── specialist.openapi.yaml
│   ├── a2a-protocol.md
│   ├── agent-card.schema.json
│   ├── orchestrator.agent-card.json
│   ├── security-agent.agent-card.json
│   └── commercial-agent.agent-card.json
├── checklists/requirements.md
└── tasks.md             # Phase 2 (/speckit-tasks — ainda não criado)
```

### Source Code (repository root)

```text
pyproject.toml                 # uv workspace raiz + config Ruff/mypy/pytest
uv.lock
.env.example
docker-compose.yml             # 3 serviços, rede interna, healthchecks, perfil dev
Makefile                       # lint · typecheck · test · up · down

packages/
└── agents_common/
    ├── pyproject.toml
    └── src/agents_common/
        ├── llm/               # LLMClient (Protocol), OpenAIClient, FakeLLMClient, retries, usage
        ├── a2a/               # helpers de card, auth X-API-Key, constantes de versão
        ├── observability/     # structlog JSON, middleware de correlation ID, redação de PII
        ├── errors/            # ProblemDetails + exception handlers
        ├── health.py          # rotas /health e /ready reutilizáveis
        └── settings.py        # BaseAgentSettings (OPENAI_*, LOG_LEVEL)

services/
├── orchestrator/
│   ├── Dockerfile
│   ├── pyproject.toml
│   ├── src/orchestrator/
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── api/               # routes_atendimento.py, routes_especialistas.py, schemas.py
│   │   ├── a2a/               # registry.py, client.py, server.py (card + endpoint próprio)
│   │   ├── domain/            # atendimento_service.py, routing.py, consolidation.py, status.py
│   │   └── prompts/           # router.md, consolidation.md
│   └── tests/
│       ├── unit/
│       ├── contract/          # OpenAPI (schemathesis), cliente A2A vs card schema
│       └── integration/       # e2e em processo com especialistas ASGI + FakeLLM
├── security_agent/
│   ├── Dockerfile
│   ├── pyproject.toml
│   ├── src/security_agent/
│   │   ├── main.py · config.py
│   │   ├── api/               # routes_consultas.py
│   │   ├── a2a/               # card.py, executor.py
│   │   ├── domain/            # security_service.py
│   │   └── prompts/system.md
│   └── tests/{unit,contract,integration}/
└── commercial_agent/
    ├── Dockerfile
    ├── pyproject.toml
    ├── data/catalogo.yaml
    ├── src/commercial_agent/
    │   ├── main.py · config.py
    │   ├── api/ · a2a/ (card.py, executor.py)
    │   ├── domain/            # commercial_service.py, catalog.py (schema + loader)
    │   └── prompts/system.md
    └── tests/{unit,contract,integration}/

tests/
├── e2e/                       # smoke contra docker compose (opcional em CI)
└── datasets/                  # roteamento.yaml (60 perguntas), ataques_prompt.yaml (≥20)
```

**Structure Decision**: monorepo com **uv workspace** — um pacote comum de infraestrutura
(`packages/agents_common`) e três serviços independentes em `services/`, cada um com
Dockerfile, testes e prompts próprios. Satisfaz o Princípio I (serviços isolados) e o VIII
(código comum sem lógica de negócio, um comando para subir tudo).

## Plano de execução (fases para `/speckit-tasks`)

| Fase | Entrega | Histórias | Critério de saída |
|------|---------|-----------|-------------------|
| 0. Fundação | workspace uv, Ruff/mypy/pytest, `.env.example`, `agents_common` (settings, logging+correlação, ProblemDetails, health, `LLMClient` + fake) | — | lint/type/test verdes no pacote comum |
| 1. Orquestrador MVP | `POST /v1/atendimentos`, validação, router LLM com resposta direta, status, Swagger, Dockerfile | US1 (P1) | cenários 1–3 do quickstart; contrato OpenAPI |
| 2. Especialista de Segurança | Agent Card, A2A server + executor, `/v1/consultas`, prompt, recusa de pedidos maliciosos, auth | US4 (parcial), US2 | contrato do card + lifecycle A2A |
| 3. Delegação A2A | registry + refresh, cliente A2A com retry/timeout, mapeamento de estados, falhas | US2, US4 | cenários 4, 5, F1–F3, F5; e2e em processo |
| 4. Especialista Comercial | catálogo YAML + schema, executor, skills, regra de não inventar preço | US3 | cenários 6–7 |
| 5. Múltiplo domínio e consolidação | `categoria=multipla`, paralelismo, consolidação, `parcial` | Edge cases | cenário 8 |
| 6. Operação | docker-compose (healthchecks, perfil dev), Agent Card do orquestrador, `/v1/especialistas`, README | US5 | quickstart §2–3 em ≤ 15 min (SC-008) |
| 7. Endurecimento | suíte de prompt injection, dataset de roteamento (live), teste de carga 20 simultâneos, auditoria de logs | SC-002/006/009/010 | metas dos SC atendidas |

Cada fase segue TDD (testes antes da implementação) e termina com todos os gates da
constituição verdes.

## Riscos e mitigações

| Risco | Mitigação |
|-------|-----------|
| Nome do modelo divergente / indisponível | `OPENAI_MODEL` configurável; `/ready` verifica configuração; teste `live` de fumaça |
| Mudanças na serialização do A2A/SDK | versão do SDK fixada no lock; testes de contrato com tipos do SDK; card declara `protocolVersion` |
| Latência do LLM estourar SC-003 | 1 só chamada no caminho direto; sem consolidação com 1 especialista; `max_output_tokens` limitado; paralelismo |
| Roteamento abaixo de 90% | descrições/exemplos ricos nos cards; dataset rotulado com teste `live`; ajuste de prompt versionado |
| Alucinação comercial | catálogo como única fonte + instrução explícita + teste SC-007 |
| Prompt injection | delimitação, saídas estruturadas, artefatos como dados, suíte de ataques |

## Complexity Tracking

Nenhuma violação da constituição a justificar. Duas escolhas que acrescentam superfície,
ambas exigidas por princípios:

| Item | Por quê | Alternativa mais simples rejeitada porque |
|------|---------|-------------------------------------------|
| Endpoint REST `/v1/consultas` nos especialistas além do A2A | Princípio II exige capacidades expostas via REST/Swagger testável | Só A2A deixaria o Swagger do especialista sem operação útil |
| Agent Card + endpoint A2A no Orquestrador | Princípio III: *cada* agente publica Agent Card | Omitir violaria o MUST; custo baixo (reusa `AtendimentoService`) |
