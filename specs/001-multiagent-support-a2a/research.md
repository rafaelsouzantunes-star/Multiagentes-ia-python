# Phase 0 — Research: Atendimento Multiagente (A2A)

**Feature**: `001-multiagent-support-a2a` | **Data**: 2026-12-10

Cada item segue o formato **Decisão / Justificativa / Alternativas consideradas**. Todos os
pontos marcados como "NEEDS CLARIFICATION" no Technical Context foram resolvidos aqui.

---

## R1. Versão do protocolo A2A e SDK

- **Decisão**: A2A **v1.0** com o SDK oficial **`a2a-sdk[fastapi]` 1.4.x** (Python ≥ 3.10).
  Binding **JSONRPC** sobre HTTP como interface preferida (`supportedInterfaces[0]`).
  Clientes enviam o cabeçalho `A2A-Version: 1.0` em toda requisição.
- **Justificativa**: v1.0 é a especificação vigente; o SDK oficial implementa o ciclo de vida
  de tarefas, o Agent Card e o servidor/cliente, reduzindo código próprio (Princípio VIII).
  JSON-RPC é o binding mais simples de depurar e não exige toolchain gRPC.
- **Alternativas**:
  - *A2A 0.3*: legado; métodos `message/send` e campo único `url` no card. Descartado — só
    seria usado via modo de compatibilidade do SDK, desnecessário aqui (somos donos dos dois
    lados).
  - *gRPC*: melhor desempenho, mas acrescenta protobuf/toolchain sem ganho para 3 serviços.
  - *HTTP+JSON (REST binding)*: válido; mantido como possível segunda interface futura.

## R2. Descoberta de especialistas (Agent Card)

- **Decisão**: cada especialista publica `GET /.well-known/agent-card.json`. O Orquestrador
  recebe apenas as **URLs base** dos especialistas por variável de ambiente
  (`SPECIALIST_URLS`), busca os cards na inicialização, guarda-os num **registro em memória**
  e re-tenta a cada `AGENT_CARD_REFRESH_SECONDS` (padrão 60 s) para os indisponíveis
  (FR-017). O roteamento usa os campos `skills[].description/tags/examples` dos cards (FR-011).
- **Justificativa**: atende ao Princípio III (descoberta por card, não conhecimento fixo) sem
  introduzir um serviço de registro.
- **Alternativas**: registro central de agentes (excesso para 2 especialistas); lista
  hard-coded de skills no Orquestrador (viola FR-011).

## R3. Estratégia de roteamento

- **Decisão**: **classificador por LLM com saída estruturada**. O Orquestrador faz uma chamada
  ao modelo com: instruções de sistema + resumo das skills dos Agent Cards carregados + a
  pergunta (delimitada como dado). O modelo devolve um JSON validado por schema
  (`RoutingDecision`): `categoria`, `especialistas` (lista de skill IDs/agentes), e — se a
  categoria for `suporte_geral` ou `fora_de_escopo` — já a `resposta_direta`. Assim o caso P1
  consome **uma única** chamada ao LLM.
- **Justificativa**: o roteamento se adapta às descrições dos cards; respostas diretas
  saem na mesma chamada (cumpre SC-003 de 10 s). Saída validada por schema (Princípio IV).
- **Alternativas**: regras/palavras-chave (frágeis, < 90% de acerto esperado — SC-002);
  embeddings + similaridade (exige índice e calibração; sem ganho claro com 2 especialistas);
  *function calling* em loop agentic (mais chamadas, latência maior).
- **Fallback**: se a saída não validar após 1 nova tentativa → categoria `suporte_geral`
  com resposta genérica e status `parcial`.

## R4. Integração com OpenAI

- **Decisão**: SDK oficial **`openai`** (async), **Responses API** com **Structured Outputs**
  (schema JSON derivado dos modelos Pydantic). Modelo configurável por `OPENAI_MODEL`,
  padrão **`chatgpt-6-luna`** (conforme spec). Parâmetros `OPENAI_TIMEOUT_SECONDS` (padrão
  20), `OPENAI_MAX_RETRIES` (padrão 2, backoff exponencial em 429/5xx),
  `OPENAI_TEMPERATURE`, `OPENAI_MAX_OUTPUT_TOKENS`. Tudo encapsulado em um
  `LLMClient` (interface/Protocol) no pacote comum; os testes usam um `FakeLLMClient`.
- **Justificativa**: Princípio IV — parametrização, encapsulamento, testabilidade, consumo
  de tokens registrado a partir de `usage` da resposta.
- **Alternativas**: Chat Completions (ainda suportado; Responses é o caminho recomendado);
  frameworks como LangChain/Agents SDK (acoplamento e camadas extras sem necessidade).
- **Divergência registrada**: a constituição cita `gpt-6-luna`; a spec cita
  `chatgpt-6-luna`. Como o identificador é variável de ambiente, não há impacto no desenho;
  recomenda-se emenda PATCH na constituição após confirmação.

## R5. Framework web e documentação

- **Decisão**: **FastAPI** + **Pydantic v2** + **Uvicorn**. OpenAPI em `/openapi.json`,
  Swagger UI em `/docs`. A aplicação A2A do SDK é **montada** na mesma app FastAPI do
  especialista (rota `/a2a/v1`), e o Agent Card é servido em `/.well-known/agent-card.json`.
- **Justificativa**: geração nativa de OpenAPI (Princípio II, stack da constituição), e o
  `a2a-sdk[fastapi]` integra-se diretamente.
- **Alternativas**: Flask + flask-smorest (síncrono, OpenAPI menos integrado); Litestar
  (ótimo, mas foge da recomendação da constituição).

## R6. Swagger para o canal A2A

- **Decisão**: o endpoint JSON-RPC A2A fica documentado no contrato
  (`contracts/a2a-protocol.md`) e no Agent Card; para que cada especialista também tenha
  uma operação testável pelo Swagger, cada um expõe `POST /v1/consultas` (REST, mesmo
  executor, mesma autenticação por API key). O Orquestrador **sempre** usa A2A; o endpoint
  REST serve a operação/testes manuais (Princípio III: "ambos coexistem").
- **Justificativa**: Swagger não descreve bem JSON-RPC; sem o endpoint REST, o Swagger do
  especialista mostraria apenas health/ready.
- **Alternativas**: documentar o JSON-RPC como um único `POST` genérico no OpenAPI (pouco
  útil para teste manual).

## R7. Autenticação entre agentes

- **Decisão**: **API key** em cabeçalho `X-API-Key`, declarada no Agent Card em
  `securitySchemes` (`apiKey`, in: header) e `security`. Cada especialista valida contra
  `A2A_API_KEY` (env). O Orquestrador lê `SECURITY_AGENT_API_KEY` /
  `COMMERCIAL_AGENT_API_KEY`. O Agent Card é público (sem chave), conforme prática do A2A.
- **Justificativa**: cumpre FR-019 e Princípio VII com o mínimo de infraestrutura.
- **Alternativas**: OAuth2 client credentials (exige IdP); mTLS (complexidade operacional).

## R8. Autenticação do cliente no Orquestrador

- **Decisão**: v1 **sem autenticação de usuário final** (premissa da spec). Opcionalmente
  `ORCHESTRATOR_API_KEY` habilita `X-API-Key` para o canal/frontend confiável; desabilitado
  por padrão em desenvolvimento.
- **Justificativa**: alinhado às Assumptions da spec; deixa o gancho pronto.

## R9. Resiliência das delegações

- **Decisão**: cliente A2A com timeout `A2A_TIMEOUT_SECONDS` (padrão 15 s),
  `A2A_MAX_RETRIES` (padrão 2) com backoff exponencial + jitter (`tenacity`) apenas para
  erros transitórios (conexão, 502/503/504, timeout). Delegações para múltiplos especialistas
  rodam em **paralelo** (`asyncio.gather`). Orçamento total da requisição:
  `REQUEST_DEADLINE_SECONDS` (padrão 30 s — SC-004). Falha de especialista → status `parcial`
  (multi) ou `falha` com mensagem amigável (único), sempre com HTTP 200 e resposta
  estruturada (SC-001).
- **Alternativas**: circuit breaker dedicado (adiável; o registro de cards já marca
  especialista indisponível e evita chamadas até a redescoberta).

## R10. Uso das tarefas A2A

- **Decisão**: `SendMessage` **bloqueante** (padrão v1.0), sem streaming nem push
  (`capabilities.streaming=false`, `pushNotifications=false`). O especialista emite
  `Task` → `WORKING` → artefato `resposta-especialista` (DataPart JSON + TextPart) →
  `COMPLETED`; ou `REJECTED` para pergunta fora do domínio / pedido malicioso; ou `FAILED`
  para erro do LLM. O Orquestrador mapeia estados → status do atendimento.
- **Justificativa**: o ciclo de vida explícito exigido pela constituição sem a complexidade
  de streaming (respostas curtas, < 20 s).
- **Alternativas**: streaming SSE (útil para UI futura; adiado).

## R11. Informações comerciais

- **Decisão**: arquivo **YAML curado** (`services/commercial_agent/data/catalogo.yaml`) com
  produtos, planos, modalidades e canais de contato, validado por schema na inicialização,
  montado como volume no container e injetado no contexto do prompt como dado delimitado.
  Instruções proíbem citar valores ausentes do catálogo (FR-013, SC-007).
- **Justificativa**: fonte única de verdade, editável sem deploy de código, sem banco
  (Princípio VIII).
- **Alternativas**: RAG com vetor (desnecessário para catálogo pequeno); banco de dados.

## R12. Mitigação de prompt injection

- **Decisão**: (1) instruções de sistema em arquivos versionados (`prompts/*.md`), separadas
  do conteúdo do usuário; (2) pergunta e respostas de especialistas inseridas entre
  delimitadores explícitos e declaradas como "dados não confiáveis"; (3) saída sempre por
  schema estruturado (o modelo não "executa" texto); (4) o Orquestrador nunca concatena a
  resposta do especialista nas suas instruções; (5) suíte de ≥ 20 ataques conhecidos nos
  testes (SC-006) — com o LLM simulado para o comportamento do sistema e, opcionalmente,
  marcada `@pytest.mark.live` contra a API real.

## R13. Observabilidade

- **Decisão**: **structlog** com saída JSON; middleware gera/propaga `X-Correlation-ID`
  (aceita o do cliente se for UUID válido). O ID vai em cabeçalho HTTP e em
  `message.metadata.correlation_id` nas chamadas A2A. Logs registram categoria, agentes,
  estados de tarefa, latências e tokens; nome e pergunta são **omitidos** (apenas tamanho e
  hash curto) — FR-029.
- **Alternativas**: OpenTelemetry completo (extra `telemetry` do SDK) — adiável; o
  correlation ID já cumpre SC-010.

## R14. Testes

- **Decisão**: **pytest** + **pytest-asyncio**; **respx** para simular HTTP; `FakeLLMClient`
  para o LLM; **schemathesis** para testes de contrato contra o OpenAPI publicado; testes de
  contrato A2A validando o Agent Card (JSON Schema em `contracts/`) e o ciclo de vida das
  tarefas usando o cliente do SDK contra o app em processo (ASGI transport); teste e2e
  orquestrador → especialistas em processo e um smoke test via Docker Compose. Conjunto
  rotulado de 60 perguntas (`tests/datasets/roteamento.yaml`) para SC-002 (execução `live`).

## R15. Empacotamento e gerência de dependências

- **Decisão**: **uv workspace** (um `pyproject.toml` raiz + um por serviço e pelo pacote
  comum, `uv.lock` único). Dockerfiles multi-stage baseados em `python:3.12-slim`, usuário
  não-root, `HEALTHCHECK` em `/health`. **Docker Compose** sobe os 3 serviços numa rede
  interna; apenas o Orquestrador publica porta ao host por padrão (especialistas expõem
  portas para o Swagger só no perfil `dev`).
- **Alternativas**: Poetry (mais lento, workspaces menos maduros); requirements.txt por
  serviço (sem lock coerente).

## R16. Qualidade

- **Decisão**: **Ruff** (lint + format) e **mypy --strict** no código de produção;
  `pre-commit` opcional; pipeline local via `make`/`uv run` com os gates da constituição.

## Referências

- A2A v1.0 builder's guide — https://aaif.io/blog/a2a-v1-0-a-builder-s-guide-part-1-discovery-tasks-and-clients
- a2a-sdk no PyPI — https://pypi.org/project/a2a-sdk/
