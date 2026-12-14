---
description: "Lista de tarefas da feature 002 — Frontend de Chat (React)"
---

# Tasks: Frontend de Chat para o Atendimento Multiagente

**Input**: Design documents from `/specs/002-frontend-chat-react/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: obrigatórios (constituição, Princípio V — TDD). Em cada história, os testes são
escritos primeiro e devem falhar antes da implementação.

**Organization**: tarefas agrupadas por história de usuário para implementação e teste
independentes.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: pode rodar em paralelo (arquivos diferentes, sem dependências pendentes)
- **[Story]**: história de usuário (US1…US5)
- Caminhos relativos à raiz do repositório; a SPA fica em `apps/chat-web/`

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: inicializar o projeto da SPA e alinhar a governança

- [ ] T001 Emendar a constituição para 1.1.0 (MINOR) adicionando a seção "Interface Web" conforme research.md R12 (TypeScript/React apenas para clientes de interface sem lógica de agente; gates ESLint + `tsc --noEmit` + Vitest; sem segredos no navegador; consumo apenas da API REST do Orquestrador) em .specify/memory/constitution.md
- [ ] T002 Criar o projeto Vite React + TypeScript em apps/chat-web/ (package.json com scripts `dev`, `build`, `preview`, `lint`, `format`, `typecheck`, `test`, `test:e2e`; index.html com `lang="pt-BR"`; src/main.tsx; tsconfig.json/tsconfig.app.json/tsconfig.node.json com `strict: true`)
- [ ] T003 Instalar dependências de runtime (react, react-dom, react-markdown, zod) e de desenvolvimento (vite, @vitejs/plugin-react, typescript, vitest, jsdom, @testing-library/react, @testing-library/user-event, @testing-library/jest-dom, msw, vitest-axe, @playwright/test, eslint, typescript-eslint, eslint-plugin-react-hooks, eslint-plugin-jsx-a11y, prettier) gerando apps/chat-web/package-lock.json
- [ ] T004 [P] Configurar ESLint (flat config: typescript-eslint strict, react-hooks, jsx-a11y) e Prettier em apps/chat-web/eslint.config.js e apps/chat-web/.prettierrc
- [ ] T005 [P] Configurar Vite (plugin React; proxy `/api` → `process.env.ORCHESTRATOR_URL ?? "http://localhost:8000"` com rewrite removendo `/api` e `timeout` ≥ 65 s, conforme contracts/orchestrator-consumption.md) e Vitest (jsdom, setup file, exclusão de tests/e2e) em apps/chat-web/vite.config.ts
- [ ] T006 [P] Criar apps/chat-web/tests/setup.ts (jest-dom, matchers do vitest-axe, servidor MSW com `onUnhandledRequest: "error"`, limpeza de sessionStorage entre testes, `crypto.randomUUID` disponível)
- [ ] T007 [P] Adicionar entradas do frontend (node_modules, dist, coverage, playwright-report, test-results) em .gitignore e apps/chat-web/.dockerignore
- [ ] T008 Integrar o frontend aos alvos `lint`, `typecheck` e `test` do Makefile (executando `npm --prefix apps/chat-web run ...` após os gates Python) e adicionar o alvo `web-dev` em Makefile

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: camada de API, regras de domínio e estado usados por todas as histórias

**⚠️ CRITICAL**: nenhuma história começa antes desta fase

### Testes da fundação (escrever primeiro)

- [ ] T009 [P] Teste de contrato: carregar specs/001-multiagent-support-a2a/contracts/orchestrator.openapi.yaml, validar o `example` de RespostaEstruturada contra o schema zod, checar que os campos obrigatórios de RespostaEstruturada, ProblemDetails e EspecialistaRegistrado existem nos schemas e que todo valor dos enums Categoria, StatusAtendimento e EstadoAgente tem rótulo em domain/agents.ts, em apps/chat-web/tests/contract/openapi-contract.test.ts
- [ ] T010 [P] Testes unitários dos schemas zod (resposta válida; enum desconhecido aceito; campo obrigatório ausente rejeitado; ProblemDetails com e sem `errors`) em apps/chat-web/tests/unit/schemas.test.ts
- [ ] T011 [P] Testes unitários do cliente HTTP com MSW: envio com `X-Correlation-ID` e corpo `{nome, pergunta}` em `/api/v1/atendimentos`; mapeamento 401/403/422/429/500/502/503/504, falha de rede, tempo limite de 60 s (timers falsos) e corpo inválido para cada `MensagemErro.falha` de data-model.md; `listarEspecialistas` em apps/chat-web/tests/unit/orchestratorClient.test.ts
- [ ] T012 [P] Testes unitários dos rótulos (agentes conhecidos e desconhecidos, estados, categorias, status) e da regra "quem respondeu" (data-model.md, seção "Quem respondeu": COMPLETED, recusa maliciosa, recusa fora do domínio, falhas, múltiplos) em apps/chat-web/tests/unit/agents.test.ts e apps/chat-web/tests/unit/responder.test.ts
- [ ] T013 [P] Testes unitários do reducer: transições do diagrama de data-model.md; validação de data-model.md ChatState.nome e MensagemUsuario.texto; bloqueio por ChatState.pendente; descarte de respostas com perguntaId diferente; limite de data-model.md ChatState.mensagens; persistência/restauração com data-model.md ChatState.versao e conversão de MensagemUsuario.estado `enviando` em erro `interrompida`, em apps/chat-web/tests/unit/chatReducer.test.ts

### Implementação da fundação

- [ ] T014 [P] Implementar os schemas zod e tipos derivados de RespostaEstruturada, AgenteConsultado, ProblemDetails e EspecialistaRegistrado (enums como string, conforme research.md R4) em apps/chat-web/src/api/schemas.ts
- [ ] T015 Implementar `enviarPergunta(nome, pergunta, correlationId, signal?)` e `listarEspecialistas()` com `fetch`, tempo limite de 60 s via AbortController, validação zod e erro tipado `FalhaAtendimento` cobrindo data-model.md MensagemErro.falha e MensagemErro.campos, em apps/chat-web/src/api/orchestratorClient.ts (depende de T014)
- [ ] T016 [P] Implementar rótulos de agentes, estados (com tom: sucesso/alerta/erro/info), categorias e status conforme data-model.md "Rótulos" em apps/chat-web/src/domain/agents.ts
- [ ] T017 [P] Implementar `quemRespondeu(resposta)` → `{respondentes, consultados}` conforme data-model.md "Quem respondeu" em apps/chat-web/src/domain/responder.ts
- [ ] T018 Implementar o `chatReducer` (ações definirNome, trocarNome, enviar, receberResposta, receberErro, tentarNovamente, novaConversa, restaurar), validações de data-model.md ChatState.nome e MensagemUsuario.texto, geração de data-model.md MensagemUsuario.correlationId, e `carregarEstado`/`salvarEstado` em `sessionStorage["chat-web:v1"]` respeitando data-model.md ChatState.versao e ChatState.mensagens, em apps/chat-web/src/domain/chatReducer.ts
- [ ] T019 [P] Criar handlers MSW reutilizáveis (respostas por categoria, parcial, falha, erros HTTP, atraso) e fábrica de RespostaEstruturada em apps/chat-web/tests/mocks/handlers.ts
- [ ] T020 [P] Criar o estilo base (variáveis de cor com contraste AA, layout flex de tela cheia responsivo ≥ 360 px, foco visível, tons de selo) em apps/chat-web/src/styles/app.css

**Checkpoint**: camada de API, domínio e estado testados — histórias podem começar

---

## Phase 3: User Story 1 - Conversar com o atendimento em formato de chat (Priority: P1) 🎯 MVP

**Goal**: informar o nome, enviar perguntas e ver pergunta e resposta em sequência

**Independent Test**: com MSW (ou o Orquestrador real), informar "Maria", enviar "Como redefino minha senha do portal?" e ver a pergunta e a resposta (que cita "Maria") na conversa

### Tests for User Story 1 ⚠️

- [ ] T021 [P] [US1] Teste de integração do App com MSW: pede o nome antes do envio; envio por botão e por Enter; Shift+Enter quebra linha; pergunta aparece imediatamente e o campo é limpo; "Preparando resposta…" durante o envio; resposta renderizada com Markdown; envio bloqueado durante atendimento; vazio/só espaços não envia; contador `n/2000` e bloqueio acima do limite; rolagem para a última mensagem, em apps/chat-web/tests/integration/us1-chat.test.tsx
- [ ] T022 [P] [US1] Teste de segurança de renderização: resposta com `<script>`, `<img onerror>` e link `javascript:` exibida como texto, sem execução, em apps/chat-web/tests/integration/safe-render.test.tsx

### Implementation for User Story 1

- [ ] T023 [P] [US1] Implementar NameGate ("Como podemos te chamar?", campo "Seu nome", botão "Começar", erro de validação conforme data-model.md ChatState.nome) em apps/chat-web/src/components/NameGate.tsx
- [ ] T024 [P] [US1] Implementar Composer (rótulo "Sua pergunta", contador, Enter/Shift+Enter, desabilitado conforme contracts/ui-behavior.md, limites de data-model.md MensagemUsuario.texto) em apps/chat-web/src/components/Composer.tsx
- [ ] T025 [P] [US1] Implementar UserMessage e TypingIndicator ("Preparando resposta…") em apps/chat-web/src/components/UserMessage.tsx e apps/chat-web/src/components/TypingIndicator.tsx
- [ ] T026 [P] [US1] Implementar AssistantMessage com o texto via react-markdown sem HTML bruto e links com `rel="noopener noreferrer"` (research.md R5) em apps/chat-web/src/components/AssistantMessage.tsx
- [ ] T027 [US1] Implementar MessageList (`role="log"`, `aria-live="polite"`, rolagem automática) em apps/chat-web/src/components/MessageList.tsx
- [ ] T028 [US1] Implementar o hook `useChat` (reducer + persistência + envio via orchestratorClient + foco no campo após resposta) em apps/chat-web/src/hooks/useChat.ts
- [ ] T029 [US1] Implementar App e ChatHeader ("Olá, {nome}") compondo NameGate, MessageList e Composer, e montar em apps/chat-web/src/main.tsx, em apps/chat-web/src/App.tsx e apps/chat-web/src/components/ChatHeader.tsx

**Checkpoint**: MVP — chat funcional de ponta a ponta

---

## Phase 4: User Story 2 - Saber quais agentes responderam (Priority: P1)

**Goal**: cada resposta mostra quem respondeu, o estado de cada agente, o assunto e os detalhes

**Independent Test**: enviar "Os dados dos meus clientes são criptografados?" e ver "Respondido por: Especialista em Segurança da Informação" com selo "Concluída" e assunto "Segurança da informação"

### Tests for User Story 2 ⚠️

- [ ] T030 [P] [US2] Teste de integração com MSW para suporte geral, segurança, comercial, múltipla, recusa maliciosa, fora do domínio e agente desconhecido: linha "Respondido por", selos por especialista com texto do estado, selo de assunto e conteúdo de "Detalhes do atendimento" (tempos, atendimento_id, correlation_id), em apps/chat-web/tests/integration/us2-agents.test.tsx

### Implementation for User Story 2

- [ ] T031 [P] [US2] Implementar AgentBadges ("Respondido por: …", selos de agentes consultados com ícone + texto + cor, selo de assunto) usando domain/agents.ts e domain/responder.ts em apps/chat-web/src/components/AgentBadges.tsx
- [ ] T032 [P] [US2] Implementar ResponseDetails (`<details>` "Detalhes do atendimento": por agente rótulo, estado, habilidade e duração em segundos; ids e horário local) em apps/chat-web/src/components/ResponseDetails.tsx
- [ ] T033 [US2] Integrar AgentBadges e ResponseDetails ao AssistantMessage em apps/chat-web/src/components/AssistantMessage.tsx

**Checkpoint**: US1 + US2 — requisito central do pedido atendido

---

## Phase 5: User Story 3 - Entender falhas e tentar de novo (Priority: P2)

**Goal**: avisos de atendimento parcial/não concluído e erros amigáveis com "Tentar novamente"

**Independent Test**: MSW com `status=falha` e especialista `INDISPONIVEL` mostra "Atendimento não concluído."; MSW com 503 mostra "temporariamente indisponível" e "Tentar novamente" reenvia com sucesso

### Tests for User Story 3 ⚠️

- [ ] T034 [P] [US3] Teste de integração com MSW: avisos de `parcial` e `falha`; cada falha HTTP/rede/tempo esgotado/corpo inválido mostra o texto de contracts/ui-behavior.md; 422 destaca o campo; "Tentar novamente" reenvia o mesmo texto com novo correlation id sem duplicar a pergunta; app utilizável após erro; aviso de 10 s ("Consultas a especialistas podem levar um pouco mais.") com timers falsos, em apps/chat-web/tests/integration/us3-errors.test.tsx

### Implementation for User Story 3

- [ ] T035 [P] [US3] Implementar ErrorMessage (texto por data-model.md MensagemErro.falha, campos de data-model.md MensagemErro.campos, botão "Tentar novamente" quando aplicável) em apps/chat-web/src/components/ErrorMessage.tsx
- [ ] T036 [US3] Adicionar ao AssistantMessage os avisos de status `parcial`/`falha` (contracts/ui-behavior.md) em apps/chat-web/src/components/AssistantMessage.tsx
- [ ] T037 [US3] Implementar no useChat o fluxo de "Tentar novamente" (ação tentarNovamente) e o aviso após 10 s de espera (TypingIndicator com mensagem estendida) em apps/chat-web/src/hooks/useChat.ts e apps/chat-web/src/components/TypingIndicator.tsx

**Checkpoint**: todos os cenários de falha tratados

---

## Phase 6: User Story 4 - Próximos passos e gestão da conversa (Priority: P3)

**Goal**: próximos passos em lista, conversa preservada ao recarregar, nova conversa e troca de nome

**Independent Test**: resposta com próximos passos mostra a lista; recarregar mantém conversa; "Nova conversa" limpa o histórico e mantém o nome

### Tests for User Story 4 ⚠️

- [ ] T038 [P] [US4] Teste de integração: lista "Próximos passos"; remontar o App restaura conversa e nome do sessionStorage; envio interrompido vira erro "O envio foi interrompido."; "Nova conversa" pede confirmação, limpa mensagens e mantém o nome; "Trocar nome" volta ao NameGate e as próximas perguntas usam o novo nome, em apps/chat-web/tests/integration/us4-session.test.tsx

### Implementation for User Story 4

- [ ] T039 [P] [US4] Renderizar "Próximos passos" como lista no AssistantMessage em apps/chat-web/src/components/AssistantMessage.tsx
- [ ] T040 [US4] Adicionar ao ChatHeader os botões "Trocar nome" e "Nova conversa" (com confirmação via `window.confirm`) ligados às ações do reducer em apps/chat-web/src/components/ChatHeader.tsx

**Checkpoint**: gestão de sessão completa

---

## Phase 7: User Story 5 - Ver a disponibilidade dos agentes (Priority: P3)

**Goal**: mostrar a disponibilidade dos especialistas sem afetar o chat

**Independent Test**: MSW com os dois disponíveis mostra ambos "disponível"; falha em `/api/v1/especialistas` mostra "desconhecido" e o chat continua funcionando

### Tests for User Story 5 ⚠️

- [ ] T041 [P] [US5] Teste de integração: lista de especialistas com rótulo e situação conforme data-model.md Especialista.disponibilidade; botão "Atualizar disponibilidade"; polling de 60 s (timers falsos); erro → "desconhecido" e envio de perguntas segue funcionando, em apps/chat-web/tests/integration/us5-availability.test.tsx

### Implementation for User Story 5

- [ ] T042 [P] [US5] Implementar o hook `useSpecialists` (carregamento, polling de 60 s, atualização manual, estado `desconhecido` em falha) em apps/chat-web/src/hooks/useSpecialists.ts
- [ ] T043 [US5] Implementar SpecialistStatus e incluí-lo no ChatHeader em apps/chat-web/src/components/SpecialistStatus.tsx e apps/chat-web/src/components/ChatHeader.tsx

**Checkpoint**: todas as histórias concluídas

---

## Phase 8: Polish & Cross-Cutting Concerns

**Purpose**: empacotamento, acessibilidade, documentação e validação ponta a ponta

- [ ] T044 [P] Teste de acessibilidade com vitest-axe (tela de nome, conversa com resposta, erro e disponibilidade) sem violações serious/critical, e verificação de navegação por teclado, em apps/chat-web/tests/integration/a11y.test.tsx
- [ ] T045 [P] Criar a configuração do nginx (serve `dist/` com fallback para index.html, cache de assets, proxy `/api/` → `${ORCHESTRATOR_URL}/` com `proxy_read_timeout 65s`, `X-API-Key: ${ORCHESTRATOR_API_KEY}` injetado no servidor, `X-Correlation-ID` repassado, `/healthz`, log sem corpo, cabeçalhos de segurança incluindo CSP sem `unsafe-inline` para scripts) em apps/chat-web/nginx/default.conf.template
- [ ] T046 Criar o Dockerfile multi-stage (node:22-alpine → `npm ci` + `npm run build`; nginx:alpine não-root na porta 8080 com template via envsubst e `HEALTHCHECK` em `/healthz`) em apps/chat-web/Dockerfile
- [ ] T047 Adicionar o serviço `chat-web` (build de apps/chat-web, porta 8080 publicada, `ORCHESTRATOR_URL=http://orchestrator:8000`, `ORCHESTRATOR_API_KEY` opcional do .env, `depends_on` orchestrator saudável, healthcheck) em docker-compose.yml
- [ ] T048 [P] Smoke e2e com Playwright contra http://localhost:8080 (nome → pergunta de suporte → resposta com "Respondido por: Atendimento (Orquestrador)"; pergunta de segurança → "Especialista em Segurança da Informação"; viewport 360 px sem rolagem horizontal) em apps/chat-web/tests/e2e/chat.spec.ts e apps/chat-web/playwright.config.ts
- [ ] T049 [P] Escrever apps/chat-web/README.md (scripts, variáveis `ORCHESTRATOR_URL`/`ORCHESTRATOR_API_KEY`, arquitetura do proxy) e atualizar o README.md raiz (seção da interface web, URL http://localhost:8080, comandos)
- [ ] T050 Rodar todos os gates (`make lint typecheck test`, `npm run build` com bundle ≤ 250 KB gzip) e corrigir pendências
- [ ] T051 Executar o roteiro de specs/002-frontend-chat-react/quickstart.md (cenários 1–14) com o Docker Compose e registrar os resultados em specs/002-frontend-chat-react/quickstart-resultados.md

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: sem dependências; T002 → T003 → (T004–T007 em paralelo) → T008
- **Foundational (Phase 2)**: depende do Setup; testes T009–T013 antes de T014–T018; bloqueia todas as histórias
- **US1 (Phase 3)**: depende da Fundação — MVP
- **US2 (Phase 4)**: depende de US1 (estende AssistantMessage)
- **US3 (Phase 5)**: depende de US1 (MessageList/useChat); independente de US2
- **US4 (Phase 6)**: depende de US1; independente de US2/US3
- **US5 (Phase 7)**: depende da Fundação e do ChatHeader (US1); independente das demais
- **Polish (Phase 8)**: depende das histórias desejadas; T046 depende de T045; T047 de T046; T048 de T047; T051 por último

### Within Each User Story

- Testes escritos e falhando antes da implementação
- Componentes folha [P] antes dos componentes que os compõem (MessageList, AssistantMessage, App)
- Checkpoint verificado antes de seguir

### Parallel Opportunities

- Fase 1: T004, T005, T006, T007
- Fase 2: todos os testes T009–T013; depois T014, T016, T017, T019, T020
- US3, US4 e US5 podem ser feitas em paralelo após US1
- Fase 8: T044, T045, T048, T049

---

## Parallel Example: User Story 1

```text
# Testes primeiro:
Task: "T021 Teste de integração do chat em tests/integration/us1-chat.test.tsx"
Task: "T022 Teste de renderização segura em tests/integration/safe-render.test.tsx"

# Componentes folha em paralelo:
Task: "T023 NameGate em src/components/NameGate.tsx"
Task: "T024 Composer em src/components/Composer.tsx"
Task: "T025 UserMessage e TypingIndicator"
Task: "T026 AssistantMessage com react-markdown"
```

## Parallel Example: User Story 2

```text
Task: "T031 AgentBadges em src/components/AgentBadges.tsx"
Task: "T032 ResponseDetails em src/components/ResponseDetails.tsx"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Fase 1 (Setup) e Fase 2 (Fundação)
2. Fase 3 (US1) → validar o chat com o Orquestrador real via `npm run dev`
3. Já entrega valor: conversar com o atendimento pelo navegador

### Incremental Delivery

1. + US2 → transparência sobre quais agentes responderam (requisito explícito do pedido)
2. + US3 → robustez a falhas
3. + US4 / US5 → conforto e operação
4. Fase 8 → Docker, e2e, documentação e roteiro de validação

---

## Notes

- [P] = arquivos diferentes, sem dependências pendentes
- Nenhuma alteração no contrato ou no código dos agentes da 001: a integração é feita pelo proxy
- Textos de UI são contratuais (contracts/ui-behavior.md) — os testes buscam por eles
- Commit ao fim de cada fase
