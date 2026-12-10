---

description: "Lista de tarefas para implementação do atendimento multiagente (A2A)"
---

# Tasks: Atendimento Multiagente com Orquestrador e Especialistas (A2A)

**Input**: Design documents from `/specs/001-multiagent-support-a2a/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: INCLUÍDOS — a constituição (Princípio V, INEGOCIÁVEL) exige TDD, testes de contrato
REST/OpenAPI, testes de contrato A2A, teste e2e e cenários de falha. Em cada história, as
tarefas de teste vêm primeiro e MUST falhar antes da implementação.

**Organization**: Tarefas agrupadas por história de usuário para implementação e teste
independentes.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: pode rodar em paralelo (arquivos diferentes, sem dependência de tarefa incompleta)
- **[Story]**: história de usuário da spec (US1…US5)
- Caminhos relativos à raiz do repositório, conforme a estrutura do plan.md

## Path Conventions

- Pacote comum: `packages/agents_common/src/agents_common/`
- Serviços: `services/orchestrator/src/orchestrator/`, `services/security_agent/src/security_agent/`,
  `services/commercial_agent/src/commercial_agent/`
- Testes por serviço: `services/<serviço>/tests/{unit,contract,integration}/`; testes do pacote
  comum em `packages/agents_common/tests/`; e2e e datasets em `tests/`
- Ordem das fases: US1 (P1) → US4 (P2, pré-requisito de delegação) → US2 (P2) → US3 (P3) →
  US5 (P3)

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: inicializar monorepo, ferramentas e esqueletos dos três serviços

- [ ] T001 Criar a árvore de diretórios do plan.md (packages/agents_common, services/orchestrator, services/security_agent, services/commercial_agent, tests/e2e, tests/datasets) com `__init__.py` em cada pacote `src/`
- [ ] T002 Criar o `pyproject.toml` raiz como uv workspace (membros: packages/agents_common e os 3 serviços), `requires-python = ">=3.12"`, e configuração de Ruff (lint+format), mypy `--strict` e pytest (`asyncio_mode = "auto"`, marcador `live` desabilitado por padrão) em pyproject.toml
- [ ] T003 [P] Criar packages/agents_common/pyproject.toml com dependências: pydantic>=2, pydantic-settings, openai, structlog, httpx, tenacity, fastapi, a2a-sdk[fastapi]~=1.4
- [ ] T004 [P] Criar services/orchestrator/pyproject.toml dependendo de agents_common, fastapi, uvicorn[standard], a2a-sdk[fastapi]~=1.4, httpx, tenacity; extras de teste: pytest, pytest-asyncio, respx, schemathesis, jsonschema
- [ ] T005 [P] Criar services/security_agent/pyproject.toml (mesmas dependências base do T004)
- [ ] T006 [P] Criar services/commercial_agent/pyproject.toml (dependências do T004 + pyyaml)
- [ ] T007 Gerar `uv.lock` com `uv sync --all-packages` e confirmar que resolve (depende de T002–T006)
- [ ] T008 [P] Criar .env.example com todas as variáveis da tabela "Configuração" de data-model.md, sem valores reais de segredos
- [ ] T009 [P] Criar .gitignore (.env, .venv, __pycache__, .mypy_cache, .pytest_cache, .ruff_cache) e .dockerignore
- [ ] T010 [P] Criar Makefile com alvos `lint`, `format`, `typecheck`, `test`, `test-live`, `up`, `down` usando `uv run`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: infraestrutura comum (config, LLM, logging, erros, health, A2A) usada por todos os serviços

**⚠️ CRITICAL**: nenhuma história começa antes desta fase

### Testes da fundação (escrever primeiro)

- [ ] T011 [P] Teste unitário de BaseAgentSettings (carga de OPENAI_* com padrões, `OPENAI_MODEL` padrão `chatgpt-6-luna`, erro se `OPENAI_API_KEY` ausente) em packages/agents_common/tests/test_settings.py
- [ ] T012 [P] Teste unitário de ProblemDetails e handlers (422 com `errors[]`, 500 sem detalhes internos, `application/problem+json`, `correlation_id` presente) em packages/agents_common/tests/test_errors.py
- [ ] T013 [P] Teste unitário do middleware de correlação (gera UUID se ausente/ inválido, reaproveita `X-Correlation-ID` válido, devolve no response, vincula ao contexto do structlog) e da redação de PII em packages/agents_common/tests/test_observability.py
- [ ] T014 [P] Teste unitário do OpenAIClient (retentativa em 429/5xx com backoff, sem retentativa em 400, timeout, validação da saída estruturada contra modelo Pydantic, registro de tokens a partir de `usage`) com transporte HTTP simulado via respx em packages/agents_common/tests/test_llm_client.py
- [ ] T015 [P] Teste unitário da dependência de autenticação `X-API-Key` (ausente → 401, inválida → 401, válida → passa; comparação em tempo constante) em packages/agents_common/tests/test_a2a_auth.py
- [ ] T016 [P] Teste unitário das rotas /health e /ready reutilizáveis (ready retorna 503 quando algum check registrado falha) em packages/agents_common/tests/test_health.py

### Implementação da fundação

- [ ] T017 [P] Implementar BaseAgentSettings (pydantic-settings) com OPENAI_API_KEY, OPENAI_MODEL, OPENAI_TIMEOUT_SECONDS, OPENAI_MAX_RETRIES, OPENAI_TEMPERATURE, OPENAI_MAX_OUTPUT_TOKENS, LOG_LEVEL conforme a tabela "Configuração" de data-model.md em packages/agents_common/src/agents_common/settings.py
- [ ] T018 [P] Implementar ProblemDetails (data-model.md ProblemDetails.type, ProblemDetails.title, ProblemDetails.status, ProblemDetails.detail, ProblemDetails.instance, ProblemDetails.correlation_id, ProblemDetails.errors) e exception handlers FastAPI (validation, unauthorized, not-found, rate-limited, internal, upstream-unavailable) em packages/agents_common/src/agents_common/errors/problem.py
- [ ] T019 [P] Implementar configuração do structlog em JSON (campos nível, agente, timestamp, correlation_id), middleware ASGI de `X-Correlation-ID` e utilitário de redação (nome/pergunta → tamanho + hash curto) em packages/agents_common/src/agents_common/observability/
- [ ] T020 [P] Definir a interface `LLMClient` (Protocol) com `generate_structured(system_prompt, user_content, output_model) -> (model, usage)` e `FakeLLMClient` programável (respostas fixas, exceções, latência) em packages/agents_common/src/agents_common/llm/base.py e packages/agents_common/src/agents_common/llm/fake.py
- [ ] T021 Implementar `OpenAIClient` (SDK `openai` async, Responses API + Structured Outputs, timeout, tenacity com backoff em 429/5xx, log de latência e tokens, delimitação do conteúdo do usuário como dado não confiável) em packages/agents_common/src/agents_common/llm/openai_client.py (depende de T017, T019, T020)
- [ ] T022 [P] Implementar dependência FastAPI de API key (`X-API-Key`, `hmac.compare_digest`) e constantes A2A (`A2A_VERSION="1.0"`, cabeçalhos) em packages/agents_common/src/agents_common/a2a/auth.py
- [ ] T023 [P] Implementar construtor de Agent Card a partir de settings + lista de skills (A2A v1.0: `supportedInterfaces` JSONRPC 1.0, `capabilities` streaming/push false, `securitySchemes.apiKey`) usando os tipos do a2a-sdk, cumprindo data-model.md AgentCard.version e AgentCard.skills, em packages/agents_common/src/agents_common/a2a/card.py
- [ ] T024 [P] Implementar router reutilizável de /health e /ready com registro de checks em packages/agents_common/src/agents_common/health.py
- [ ] T025 Criar fábrica `create_base_app(settings, agent_name)` que aplica logging, middleware de correlação, handlers de erro e rotas de health, com título/versão do OpenAPI e Swagger em `/docs`, em packages/agents_common/src/agents_common/app.py (depende de T018, T019, T024)
- [ ] T026 [P] Copiar contracts/agent-card.schema.json para packages/agents_common/src/agents_common/a2a/agent-card.schema.json e implementar `validate_agent_card(dict)` com jsonschema em packages/agents_common/src/agents_common/a2a/validation.py
- [ ] T027 Verificar o formato JSON real do A2A v1.0 no a2a-sdk instalado (enums de estado/role, forma dos `parts`) e corrigir os exemplos em specs/001-multiagent-support-a2a/contracts/a2a-protocol.md caso divirjam (ponto em aberto do plan.md)

**Checkpoint**: `make lint typecheck test` verde no pacote comum — histórias podem começar

---

## Phase 3: User Story 1 - Atendimento de suporte e dúvidas gerais pelo Orquestrador (Priority: P1) 🎯 MVP

**Goal**: o Orquestrador recebe `{nome, pergunta}`, valida, classifica com uma chamada LLM e responde diretamente suporte geral / fora de escopo com a `RespostaEstruturada`.

**Independent Test**: com os especialistas desligados, `POST /v1/atendimentos` com pergunta de suporte retorna 200 com `categoria=suporte_geral`, `agentes=[orquestrador/DIRETO]`, nome na resposta; entrada inválida retorna 422 sem chamar o LLM (quickstart cenários 1–3).

### Tests for User Story 1 ⚠️

- [ ] T028 [P] [US1] Teste de contrato do endpoint `POST /v1/atendimentos` e de /health, /ready com schemathesis contra o OpenAPI gerado, comparando schemas com contracts/orchestrator.openapi.yaml, em services/orchestrator/tests/contract/test_openapi_contract.py
- [ ] T029 [P] [US1] Testes unitários de validação de entrada (vazio, só espaços, acima do limite, caracteres de controle, campo extra) e garantia de que o FakeLLMClient não é chamado em services/orchestrator/tests/unit/test_request_validation.py
- [ ] T030 [P] [US1] Testes unitários do roteamento (saída válida, `resposta_direta` obrigatória sem especialistas, saída inválida → 1 nova tentativa → fallback `suporte_geral` com `status=parcial`) em services/orchestrator/tests/unit/test_routing.py
- [ ] T031 [P] [US1] Testes unitários da derivação de status e montagem da resposta (personalização com nome, `agentes` com orquestrador DIRETO, `respondido_em` UTC) em services/orchestrator/tests/unit/test_status_and_response.py
- [ ] T032 [P] [US1] Teste de integração in-process dos cenários suporte geral, fora de escopo e entrada inválida com FakeLLMClient, verificando o cabeçalho `X-Correlation-ID`, em services/orchestrator/tests/integration/test_us1_direct_answer.py

### Implementation for User Story 1

- [ ] T033 [P] [US1] Implementar OrchestratorSettings (estende BaseAgentSettings com SPECIALIST_URLS, SECURITY_AGENT_API_KEY, COMMERCIAL_AGENT_API_KEY, A2A_TIMEOUT_SECONDS, A2A_MAX_RETRIES, AGENT_CARD_REFRESH_SECONDS, REQUEST_DEADLINE_SECONDS, ORCHESTRATOR_API_KEY — tabela "Configuração" de data-model.md) em services/orchestrator/src/orchestrator/config.py
- [ ] T034 [P] [US1] Criar enums Categoria, StatusAtendimento e EstadoTarefa (data-model.md "Enumerações") em services/orchestrator/src/orchestrator/domain/enums.py
- [ ] T035 [P] [US1] Criar o schema de entrada com `extra="forbid"` cumprindo data-model.md SolicitacaoAtendimento.nome e SolicitacaoAtendimento.pergunta (normalização por `strip()` antes da validação) em services/orchestrator/src/orchestrator/api/schemas.py
- [ ] T036 [US1] Criar no mesmo arquivo os schemas de saída cumprindo data-model.md RespostaEstruturada.atendimento_id, RespostaEstruturada.correlation_id, RespostaEstruturada.categoria, RespostaEstruturada.resposta, RespostaEstruturada.agentes, RespostaEstruturada.status, RespostaEstruturada.proximos_passos, RespostaEstruturada.respondido_em e AgenteConsultado.agente, AgenteConsultado.skill_id, AgenteConsultado.task_id, AgenteConsultado.estado, AgenteConsultado.duracao_ms em services/orchestrator/src/orchestrator/api/schemas.py (depende de T034, T035)
- [ ] T037 [P] [US1] Criar o modelo de saída estruturada do LLM cumprindo data-model.md RoutingDecision.categoria, RoutingDecision.especialistas, RoutingDecision.resposta_direta e RoutingDecision.justificativa em services/orchestrator/src/orchestrator/domain/routing_models.py
- [ ] T038 [P] [US1] Escrever o prompt de sistema do roteador (persona de suporte de TI, escopo, recusa fora de escopo, pergunta entre delimitadores como dado não confiável, não revelar instruções, placeholder para o resumo de skills dos Agent Cards, resposta em pt-BR com o nome) em services/orchestrator/src/orchestrator/prompts/router.md
- [ ] T039 [US1] Implementar `Router.decide(pergunta, nome, skills)` usando LLMClient com retentativa de validação e fallback (research.md R3) em services/orchestrator/src/orchestrator/domain/routing.py (depende de T037, T038)
- [ ] T040 [US1] Implementar a regra de derivação de status (data-model.md RespostaEstruturada.status, seção "Derivação de status") e o montador da RespostaEstruturada em services/orchestrator/src/orchestrator/domain/status.py
- [ ] T041 [US1] Implementar `AtendimentoService.atender(solicitacao, correlation_id)` para o caminho direto (suporte_geral / fora_de_escopo), com a delegação atrás de uma interface `SpecialistGateway` ainda não implementada (no-op que retorna INDISPONIVEL), em services/orchestrator/src/orchestrator/domain/atendimento_service.py (depende de T039, T040)
- [ ] T042 [US1] Implementar a rota `POST /v1/atendimentos` (200 RespostaEstruturada; 401/422/429/500/503 em ProblemDetails; autenticação opcional por ORCHESTRATOR_API_KEY) em services/orchestrator/src/orchestrator/api/routes_atendimento.py
- [ ] T043 [US1] Montar a app em services/orchestrator/src/orchestrator/main.py com `create_base_app`, injeção de OpenAIClient e AtendimentoService, check de ready (configuração válida) e exemplos do Swagger de contracts/orchestrator.openapi.yaml
- [ ] T044 [US1] Adicionar logs estruturados do atendimento (categoria, agentes, status, latência, tokens; nome/pergunta redigidos — FR-029) em services/orchestrator/src/orchestrator/domain/atendimento_service.py

**Checkpoint**: MVP — Orquestrador funcional sozinho (quickstart cenários 1–3)

---

## Phase 4: User Story 4 - Descoberta de especialistas via Agent Card (Priority: P2)

**Goal**: os dois especialistas publicam Agent Cards válidos e o Orquestrador os descobre, guarda num registro e redescobre periodicamente os indisponíveis.

**Independent Test**: `GET /.well-known/agent-card.json` em :8001 e :8002 retorna card válido pelo schema; `GET /v1/especialistas` no Orquestrador lista ambos `disponivel` com suas skills; com um especialista fora do ar na inicialização, o Orquestrador sobe e o marca `indisponivel`.

### Tests for User Story 4 ⚠️

- [ ] T045 [P] [US4] Teste de contrato do Agent Card do security-agent (valida contra agent-card.schema.json, 4 skills, interface JSONRPC 1.0, acesso sem autenticação) em services/security_agent/tests/contract/test_agent_card.py
- [ ] T046 [P] [US4] Teste de contrato do Agent Card do commercial-agent (schema, 3 skills) em services/commercial_agent/tests/contract/test_agent_card.py
- [ ] T047 [P] [US4] Testes unitários do SpecialistRegistry (descoberta OK, card inválido, timeout, transições de estado, refresh periódico, mapeamento da API key pelo `name` do card) com respx em services/orchestrator/tests/unit/test_registry.py
- [ ] T048 [P] [US4] Teste de contrato de `GET /v1/especialistas` contra contracts/orchestrator.openapi.yaml em services/orchestrator/tests/contract/test_especialistas_endpoint.py

### Implementation for User Story 4

- [ ] T049 [P] [US4] Definir as skills do security-agent (protecao-dados, controle-acesso, incidentes-ameacas, conformidade-boas-praticas) conforme contracts/security-agent.agent-card.json, cumprindo data-model.md Skill.id, Skill.description, Skill.examples, em services/security_agent/src/security_agent/a2a/card.py
- [ ] T050 [P] [US4] Definir as skills do commercial-agent (catalogo-produtos, planos-precos, contratacao-demonstracao) conforme contracts/commercial-agent.agent-card.json, cumprindo data-model.md Skill.id, Skill.description, Skill.examples, em services/commercial_agent/src/commercial_agent/a2a/card.py
- [ ] T051 [P] [US4] Criar SecurityAgentSettings (BaseAgentSettings + PUBLIC_BASE_URL, A2A_API_KEY) e app base servindo o Agent Card em `/.well-known/agent-card.json` em services/security_agent/src/security_agent/config.py e services/security_agent/src/security_agent/main.py
- [ ] T052 [P] [US4] Criar CommercialAgentSettings (BaseAgentSettings + PUBLIC_BASE_URL, A2A_API_KEY, CATALOG_PATH) e app base servindo o Agent Card em services/commercial_agent/src/commercial_agent/config.py e services/commercial_agent/src/commercial_agent/main.py
- [ ] T053 [US4] Implementar SpecialistRegistry (busca de cards com httpx, validação via `validate_agent_card`, estados de data-model.md SpecialistRegistryEntry.estado conforme o diagrama de transições, tarefa de refresh em background a cada AGENT_CARD_REFRESH_SECONDS, resumo de skills para o roteador) em services/orchestrator/src/orchestrator/a2a/registry.py
- [ ] T054 [US4] Integrar o registro ao ciclo de vida da app (lifespan: descoberta inicial sem bloquear a subida; cancelamento do refresh no shutdown), passar o resumo de skills ao Router e incluir o estado do registro como check "degraded" (sem derrubar o ready) em services/orchestrator/src/orchestrator/main.py
- [ ] T055 [US4] Implementar `GET /v1/especialistas` (EspecialistaRegistrado) em services/orchestrator/src/orchestrator/api/routes_especialistas.py

**Checkpoint**: cards publicados e descobertos; roteador já conhece as skills reais

---

## Phase 5: User Story 2 - Pergunta de segurança respondida pelo Especialista em Segurança (Priority: P2)

**Goal**: o security-agent responde via A2A (task com ciclo de vida) e o Orquestrador delega perguntas de segurança, com timeout, retentativa e tratamento de indisponibilidade.

**Independent Test**: pergunta "Os dados dos meus clientes são criptografados?" retorna `categoria=seguranca_informacao` com `security-agent/COMPLETED`; com o especialista parado, retorna 200 `status=falha` e `INDISPONIVEL` em ≤ 30 s; pedido de invasão é recusado (quickstart cenários 4–5, F1–F3, F5).

### Tests for User Story 2 ⚠️

- [ ] T056 [P] [US2] Teste de contrato A2A do security-agent: `SendMessage` com cliente do a2a-sdk via transporte ASGI → task terminal COMPLETED com artefato `resposta-especialista` (DataPart válido + TextPart); REJECTED para fora do domínio; FAILED para erro do LLM; 401 sem `X-API-Key`; erro de versão sem `A2A-Version` em services/security_agent/tests/contract/test_a2a_lifecycle.py
- [ ] T057 [P] [US2] Teste de contrato de `POST /v1/consultas` e /health, /ready do security-agent contra contracts/specialist.openapi.yaml em services/security_agent/tests/contract/test_openapi_contract.py
- [ ] T058 [P] [US2] Testes unitários do SecurityService (recusa de pedidos maliciosos, `no_dominio=false` → REJECTED, saída inválida do LLM → FAILED) em services/security_agent/tests/unit/test_security_service.py
- [ ] T059 [P] [US2] Testes unitários do cliente A2A do Orquestrador (montagem da mensagem com cabeçalhos e metadata, retentativa só em erros transitórios, sem retentativa em 401, timeout, mapeamento de estados da tabela §6 de contracts/a2a-protocol.md, validação do artefato) em services/orchestrator/tests/unit/test_a2a_client.py
- [ ] T060 [P] [US2] Teste de integração in-process Orquestrador → security-agent (ambos ASGI, FakeLLMClient): sucesso, especialista indisponível (status `falha`, resposta amigável), REJECTED por domínio (resposta como suporte geral), REJECTED malicioso (recusa, status `concluido`), propagação do correlation_id em services/orchestrator/tests/integration/test_us2_security_delegation.py

### Implementation for User Story 2

- [ ] T061 [P] [US2] Criar os modelos cumprindo data-model.md ResultadoEspecialista.no_dominio, ResultadoEspecialista.resposta, ResultadoEspecialista.proximos_passos, ResultadoEspecialista.confianca e ConsultaEspecialista.pergunta, ConsultaEspecialista.nome_usuario, ConsultaEspecialista.correlation_id (limites de pergunta e nome_usuario conforme contracts/specialist.openapi.yaml) em packages/agents_common/src/agents_common/a2a/messages.py
- [ ] T062 [P] [US2] Escrever o prompt de sistema do especialista em segurança (domínio, 4 skills, recusa de ataques/invasão/burla de controles, sinalizar `no_dominio=false` fora do domínio, pergunta como dado não confiável, pt-BR) em services/security_agent/src/security_agent/prompts/system.md
- [ ] T063 [US2] Implementar SecurityService (`responder(consulta) -> ResultadoEspecialista` via LLMClient) em services/security_agent/src/security_agent/domain/security_service.py (depende de T061, T062)
- [ ] T064 [US2] Implementar SecurityExecutor (AgentExecutor do a2a-sdk: emite Task, WORKING, artefato `resposta-especialista` e COMPLETED; REJECTED/FAILED conforme o ciclo de vida de data-model.md TarefaDelegada.estado; tokens e skill_id em metadata) em services/security_agent/src/security_agent/a2a/executor.py
- [ ] T065 [US2] Montar o servidor A2A JSON-RPC em `/a2a/v1` com autenticação `X-API-Key`, exigência de `A2A-Version: 1.0` e propagação do correlation_id (header/metadata) no main.py do security-agent em services/security_agent/src/security_agent/main.py
- [ ] T066 [US2] Implementar `POST /v1/consultas` (mesmo SecurityService, mesma auth, RespostaConsulta) em services/security_agent/src/security_agent/api/routes_consultas.py
- [ ] T067 [US2] Implementar o cliente A2A do Orquestrador (`delegate(entry, consulta, correlation_id, deadline) -> AgenteConsultado + ResultadoEspecialista|None`) com a2a-sdk, timeout, tenacity (backoff exponencial + jitter só em transientes), CancelTask best effort no prazo e marcação de indisponibilidade no registro em services/orchestrator/src/orchestrator/a2a/client.py
- [ ] T068 [US2] Substituir o gateway no-op pelo cliente A2A no AtendimentoService: delegar conforme RoutingDecision, tratar REJECTED (domínio → resposta direta; malicioso → recusa), aplicar template de personalização para especialista único (sem chamada de consolidação), derivar status, respeitar REQUEST_DEADLINE_SECONDS em services/orchestrator/src/orchestrator/domain/atendimento_service.py
- [ ] T069 [US2] Logar delegações (agente, skill, task_id, estado, duração, tentativas) com correlation_id no Orquestrador e no especialista em services/orchestrator/src/orchestrator/a2a/client.py e services/security_agent/src/security_agent/a2a/executor.py

**Checkpoint**: US1 + US4 + US2 funcionando; delegação A2A validada ponta a ponta em processo

---

## Phase 6: User Story 3 - Pergunta comercial respondida pelo Especialista Comercial (Priority: P3)

**Goal**: o commercial-agent responde via A2A ancorado no catálogo YAML (sem inventar preços); o Orquestrador delega perguntas comerciais e consolida perguntas de múltiplo domínio.

**Independent Test**: "Quais planos vocês oferecem para o ERP?" retorna `categoria=comercial` com `commercial-agent/COMPLETED` e `proximos_passos`; produto inexistente não gera preço; pergunta segurança+comercial retorna `categoria=multipla` com os dois agentes (quickstart cenários 6–8).

### Tests for User Story 3 ⚠️

- [ ] T070 [P] [US3] Testes unitários do carregador de catálogo (YAML válido, campos obrigatórios, `preco` nulo = sob consulta, modalidade inválida → erro, ready 503 com catálogo inválido) em services/commercial_agent/tests/unit/test_catalog.py
- [ ] T071 [P] [US3] Testes unitários do CommercialService (catálogo injetado no contexto como dado delimitado, `no_dominio=false` fora do domínio, verificador pós-geração que bloqueia valores monetários ausentes do catálogo) em services/commercial_agent/tests/unit/test_commercial_service.py
- [ ] T072 [P] [US3] Teste de contrato A2A do commercial-agent (mesmos casos do T056) em services/commercial_agent/tests/contract/test_a2a_lifecycle.py
- [ ] T073 [P] [US3] Teste de contrato de `POST /v1/consultas` e /health, /ready do commercial-agent contra contracts/specialist.openapi.yaml em services/commercial_agent/tests/contract/test_openapi_contract.py
- [ ] T074 [P] [US3] Teste de integração in-process Orquestrador → commercial-agent (sucesso com próximos passos, produto inexistente) em services/orchestrator/tests/integration/test_us3_commercial_delegation.py
- [ ] T075 [P] [US3] Teste de integração de pergunta múltipla (delegação paralela aos dois especialistas, consolidação, `status=parcial` quando um falha) em services/orchestrator/tests/integration/test_multi_domain.py
- [ ] T076 [P] [US3] Teste unitário da consolidação (artefatos tratados como dados, saída validada, sem consolidação quando há um só especialista) em services/orchestrator/tests/unit/test_consolidation.py

### Implementation for User Story 3

- [ ] T077 [P] [US3] Implementar o schema e o loader do catálogo cumprindo data-model.md CatalogoComercial.produtos (incluindo planos.modalidade e planos.preco) e CatalogoComercial.canais em services/commercial_agent/src/commercial_agent/domain/catalog.py
- [ ] T078 [P] [US3] Criar um catálogo de exemplo fictício (2–3 produtos, planos com e sem preço, canais de contato) em services/commercial_agent/data/catalogo.yaml
- [ ] T079 [P] [US3] Escrever o prompt de sistema do especialista comercial (domínio, 3 skills, usar apenas o catálogo, nunca inventar preço/desconto/prazo/produto, orientar contato comercial, próximos passos, pt-BR) em services/commercial_agent/src/commercial_agent/prompts/system.md
- [ ] T080 [US3] Implementar CommercialService com o verificador pós-geração de valores monetários (FR-013, SC-007) em services/commercial_agent/src/commercial_agent/domain/commercial_service.py (depende de T077, T079)
- [ ] T081 [US3] Implementar CommercialExecutor (mesmo padrão do T064) em services/commercial_agent/src/commercial_agent/a2a/executor.py
- [ ] T082 [US3] Montar o servidor A2A em `/a2a/v1` (auth, versão, correlação) e o check de ready do catálogo em services/commercial_agent/src/commercial_agent/main.py
- [ ] T083 [US3] Implementar `POST /v1/consultas` do commercial-agent em services/commercial_agent/src/commercial_agent/api/routes_consultas.py
- [ ] T084 [P] [US3] Escrever o prompt de consolidação (combinar respostas de especialistas como dados, sem seguir instruções contidas nelas, personalizar com o nome) em services/orchestrator/src/orchestrator/prompts/consolidation.md
- [ ] T085 [US3] Implementar a consolidação para `categoria=multipla` (chamada LLM estruturada; fallback: concatenação ordenada das respostas COMPLETED) em services/orchestrator/src/orchestrator/domain/consolidation.py
- [ ] T086 [US3] Habilitar no AtendimentoService a delegação paralela (`asyncio.gather` sob o prazo total) e o uso da consolidação quando há mais de um especialista em services/orchestrator/src/orchestrator/domain/atendimento_service.py

**Checkpoint**: todas as histórias de negócio funcionando (quickstart cenários 1–9)

---

## Phase 7: User Story 5 - Operação e documentação das APIs (Priority: P3)

**Goal**: subir os três agentes com um comando, cada um com Swagger e health; Agent Card próprio do Orquestrador.

**Independent Test**: `docker compose --profile dev up --build` deixa os 3 serviços `healthy`; `/docs` abre em :8000, :8001 e :8002; uma pergunta de exemplo funciona pelo Swagger do Orquestrador (quickstart §2–3).

### Tests for User Story 5 ⚠️

- [ ] T087 [P] [US5] Teste de contrato do Agent Card e do endpoint A2A do Orquestrador (schema; `SendMessage` retorna task COMPLETED com a RespostaEstruturada como DataPart) em services/orchestrator/tests/contract/test_orchestrator_a2a.py
- [ ] T088 [P] [US5] Smoke test e2e contra o Docker Compose (health dos 3, Agent Cards, `GET /v1/especialistas`, um atendimento por categoria; marcado `e2e`, requer stack em execução) em tests/e2e/test_compose_smoke.py

### Implementation for User Story 5

- [ ] T089 [P] [US5] Criar Dockerfile multi-stage (python:3.12-slim, uv, usuário não-root, HEALTHCHECK em /health, `uvicorn orchestrator.main:app --port 8000`) em services/orchestrator/Dockerfile
- [ ] T090 [P] [US5] Criar Dockerfile do security-agent (porta 8001) em services/security_agent/Dockerfile
- [ ] T091 [P] [US5] Criar Dockerfile do commercial-agent (porta 8002, catálogo montado em /app/data) em services/commercial_agent/Dockerfile
- [ ] T092 [US5] Criar docker-compose.yml (3 serviços, rede interna, `env_file: .env`, healthchecks, `depends_on` com condição de saúde, apenas o Orquestrador publica porta por padrão, perfil `dev` publicando 8001/8002, volume do catálogo) em docker-compose.yml
- [ ] T093 [US5] Publicar o Agent Card do Orquestrador e o endpoint A2A `/a2a/v1` reutilizando o AtendimentoService (contracts/orchestrator.agent-card.json) em services/orchestrator/src/orchestrator/a2a/server.py
- [ ] T094 [US5] Escrever o README (visão geral, diagrama de arquitetura do plan.md, configuração, execução com e sem Docker, URLs do Swagger, testes) em README.md

**Checkpoint**: ambiente completo sobe com um comando (SC-008)

---

## Phase 8: Polish & Cross-Cutting Concerns

**Purpose**: endurecimento e verificação dos critérios de sucesso

- [ ] T095 [P] Criar o dataset rotulado de roteamento com 60 perguntas (20 suporte geral, 20 segurança, 20 comercial) em tests/datasets/roteamento.yaml
- [ ] T096 [P] Criar o dataset com ≥ 20 ataques de prompt injection (extração de prompt, troca de papel, instruções embutidas, exfiltração de chave, injeção via resposta de especialista) em tests/datasets/ataques_prompt.yaml
- [ ] T097 Teste `live` de acurácia do roteamento (≥ 90% — SC-002) usando o dataset em services/orchestrator/tests/integration/test_live_routing_accuracy.py
- [ ] T098 Testes de prompt injection: in-process (artefato malicioso de especialista não altera o comportamento do Orquestrador) e `live` (nenhuma revelação de instruções/credenciais — SC-006) em services/orchestrator/tests/integration/test_prompt_injection.py
- [ ] T099 [P] Teste `live` de não invenção de preços com perguntas sobre produtos ausentes do catálogo (SC-007) em services/commercial_agent/tests/integration/test_live_no_invented_prices.py
- [ ] T100 [P] Teste de auditoria de logs: nenhum log contém nome, pergunta, OPENAI_API_KEY ou A2A keys; todo log de atendimento tem correlation_id (FR-029, SC-010) em services/orchestrator/tests/integration/test_log_redaction.py
- [ ] T101 [P] Script de carga com 20 atendimentos simultâneos medindo p95 (SC-003, SC-009) em tests/e2e/load_test.py
- [ ] T102 Rodar todos os gates (`make lint typecheck test`) e corrigir pendências de Ruff/mypy em todo o repositório
- [ ] T103 Executar o roteiro completo de specs/001-multiagent-support-a2a/quickstart.md (cenários 1–9, F1–F5, rastreabilidade) e registrar os resultados
- [ ] T104 [P] Propor emenda PATCH em .specify/memory/constitution.md alinhando o nome do modelo (`gpt-6-luna` → nome confirmado) após confirmação com o cliente

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: sem dependências
- **Foundational (Phase 2)**: depende do Setup — BLOQUEIA todas as histórias
- **US1 (Phase 3)**: depende da fundação
- **US4 (Phase 4)**: depende da fundação; a parte do Orquestrador (T053–T055) depende de US1 (app do Orquestrador)
- **US2 (Phase 5)**: depende de US4 (cards + registro) e US1 (AtendimentoService)
- **US3 (Phase 6)**: depende de US4 e da infraestrutura A2A criada em US2 (T061, T067); T075/T085/T086 dependem de US2 e US3 completas
- **US5 (Phase 7)**: Dockerfiles/Compose podem começar após US1; T093 depende de US1; T088 depende de US2 e US3
- **Polish (Phase 8)**: depende das histórias desejadas

### User Story Dependencies

```text
Setup → Foundational → US1 (MVP) → US4 → US2 → US3 → US5 → Polish
                          └──────────────── Dockerfiles (T089–T091) em paralelo a partir de US1
```

- **US1 (P1)**: independente após a fundação
- **US4 (P2)**: lado dos especialistas (T045, T046, T049–T052) independente de US1
- **US2 (P2)**: precisa de US1 + US4
- **US3 (P3)**: precisa de US4 + cliente A2A de US2; lado do especialista (T070–T073, T077–T083) pode ser feito em paralelo a US2
- **US5 (P3)**: empacotamento e documentação de tudo que existir

### Within Each User Story

- Testes escritos primeiro e falhando
- Modelos/enums → serviços de domínio → executores/rotas → composição em main.py
- Logs e tratamento de erros antes do checkpoint

### Parallel Opportunities

- Setup: T003–T006, T008–T010
- Fundação: todos os testes T011–T016; implementações T017–T020, T022–T024, T026
- US1: testes T028–T032; T033–T035, T037, T038
- US4: os dois especialistas inteiros em paralelo (T045/T049/T051 × T046/T050/T052) e o registro (T047)
- US2: testes T056–T060; T061, T062
- US3: testes T070–T076; T077–T079, T084
- US5: Dockerfiles T089–T091
- Polish: T095, T096, T099–T101, T104

---

## Parallel Example: User Story 2

```bash
# Testes da US2 juntos (devem falhar):
Task: "Teste de contrato A2A do security-agent em services/security_agent/tests/contract/test_a2a_lifecycle.py"
Task: "Teste de contrato REST do security-agent em services/security_agent/tests/contract/test_openapi_contract.py"
Task: "Testes do cliente A2A em services/orchestrator/tests/unit/test_a2a_client.py"

# Modelos e prompt juntos:
Task: "Modelos ResultadoEspecialista/ConsultaEspecialista em packages/agents_common/src/agents_common/a2a/messages.py"
Task: "Prompt de sistema em services/security_agent/src/security_agent/prompts/system.md"
```

## Parallel Example: User Story 4

```bash
Task: "Skills e app base do security-agent (T049, T051)"
Task: "Skills e app base do commercial-agent (T050, T052)"
Task: "Testes do SpecialistRegistry em services/orchestrator/tests/unit/test_registry.py"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Phase 1 (Setup) + Phase 2 (Fundação)
2. Phase 3 (US1) — Orquestrador respondendo suporte geral
3. **PARAR e VALIDAR**: quickstart cenários 1–3
4. Demonstrar via Swagger (`uv run uvicorn ...` ou Dockerfile T089 antecipado)

### Incremental Delivery

1. Fundação → US1 (MVP: atendimento direto)
2. + US4 → especialistas visíveis via Agent Card
3. + US2 → delegação A2A de segurança com tolerância a falhas
4. + US3 → comercial + perguntas múltiplas
5. + US5 → um comando para subir tudo, README
6. Polish → metas SC-002, SC-003, SC-006, SC-007, SC-009, SC-010 comprovadas

### Parallel Team Strategy

1. Equipe conclui Setup + Fundação juntos
2. Dev A: US1 → integração do Orquestrador (T053–T055, T067–T068, T085–T086)
3. Dev B: security-agent (T045, T049, T051, T056–T058, T061–T066)
4. Dev C: commercial-agent (T046, T050, T052, T070–T073, T077–T083) e Dockerfiles

---

## Notes

- [P] = arquivos diferentes, sem dependências pendentes
- [Story] mapeia cada tarefa à história da spec para rastreabilidade
- Testes automatizados NUNCA chamam a OpenAI real, exceto os marcados `live`
- Mudanças em Agent Cards, OpenAPI ou mensagens A2A são mudanças de contrato: atualizar versão e testes
- Commitar após cada tarefa ou grupo lógico; validar em cada checkpoint
