# Implementation Plan: Frontend de Chat para o Atendimento Multiagente

**Branch**: `002-frontend-chat-react` | **Date**: 2026-12-14 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/002-frontend-chat-react/spec.md`

## Summary

Construir uma SPA **React + TypeScript (Vite)** com experiência de chat que envia `{nome,
pergunta}` ao Orquestrador (`POST /v1/atendimentos`) e exibe a resposta estruturada como mensagem,
destacando **quem respondeu** (Orquestrador ou especialistas), o estado de cada agente, a
categoria, o status do atendimento e os próximos passos. A SPA é servida por **nginx**, que
também faz proxy reverso de `/api` para o Orquestrador (mesma origem, sem CORS, chave de API
injetada no servidor). Estado local via `useReducer` + `sessionStorage`; respostas validadas com
**zod**; texto renderizado com **react-markdown** sem HTML bruto. Testes com Vitest, React Testing
Library, MSW e vitest-axe; smoke e2e com Playwright contra o Compose. Detalhes em
[research.md](research.md).

## Technical Context

**Language/Version**: TypeScript 5.x (`strict`), React 19; Node.js ≥ 20 apenas para build/testes

**Primary Dependencies**: Vite, react-markdown, zod; nginx (alpine) para servir e fazer proxy

**Storage**: `sessionStorage` do navegador (conversa e nome da sessão); nada no servidor

**Testing**: Vitest + React Testing Library + @testing-library/user-event (jsdom), MSW,
vitest-axe; Playwright (smoke e2e, opcional, contra Docker Compose)

**Target Platform**: navegadores modernos (2 últimas versões de Chrome, Edge, Firefox, Safari),
desktop e mobile ≥ 360 px; container Linux (nginx) para servir

**Project Type**: web application — frontend SPA que consome a API do Orquestrador (feature 001)

**Performance Goals**: pronto para uso < 2 s (SC-005); pergunta na tela < 100 ms (SC-003);
bundle inicial ≤ 250 KB gzip

**Constraints**: nenhum segredo no navegador; tempo limite de 60 s por atendimento; acessível
(WCAG 2.1 AA); textos em pt-BR; sem mudança no contrato da API da 001

**Scale/Scope**: 1 tela, ~10 componentes, 2 endpoints consumidos (`POST /v1/atendimentos`,
`GET /v1/especialistas`)

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Princípio | Avaliação | Situação |
|-----------|-----------|----------|
| I. 1 Orquestrador + 2 Especialistas | A SPA não é um agente; não altera a topologia | ✅ |
| II. API REST com contrato OpenAPI | Consome apenas endpoints documentados em `orchestrator.openapi.yaml`; teste de contrato valida os exemplos do OpenAPI contra os schemas do cliente | ✅ |
| III. Comunicação exclusiva via A2A | A2A rege a comunicação **entre agentes**; a SPA é cliente humano do Orquestrador via REST, sem falar com especialistas | ✅ |
| IV. OpenAI centralizada | A SPA não chama a OpenAI | ✅ |
| V. Testes primeiro e de contrato | TDD com Vitest/RTL; MSW simula o Orquestrador; teste de contrato com o OpenAPI; cenários de falha cobertos; smoke e2e | ✅ |
| VI. Observabilidade | `X-Correlation-ID` gerado por pergunta e exibido na UI; nginx registra acesso sem corpo (sem nome/pergunta) | ✅ |
| VII. Segurança e segredos | Chave do Orquestrador só no nginx (env); texto do modelo nunca interpretado como HTML; entradas validadas antes do envio | ✅ |
| VIII. Simplicidade e deploy | Sem backend próprio nem infra nova; uma imagem; sobe no mesmo `docker compose` | ✅ |
| Restrições técnicas — "Linguagem: Python 3.12" | A interface usa TypeScript/React (exigência do cliente) | ⚠️ justificado em Complexity Tracking; emenda MINOR 1.1.0 proposta (R12) |
| Quality Gates (lint, tipos, testes, lockfile) | ESLint + Prettier, `tsc --noEmit`, Vitest, `package-lock.json`; integrados ao `Makefile` | ✅ |

**Resultado**: aprovado com uma exceção justificada. **Re-check pós-design**: o desenho (proxy
nginx, zod, reducer puro, MSW) mantém todos os itens; nenhuma nova violação.

## Project Structure

### Documentation (this feature)

```text
specs/002-frontend-chat-react/
├── plan.md              # Este arquivo
├── research.md          # Fase 0
├── data-model.md        # Fase 1 — estado da UI, mapeamentos e regras
├── quickstart.md        # Fase 1 — roteiro de validação
├── contracts/
│   ├── orchestrator-consumption.md   # endpoints/headers/erros consumidos e mapeamento de falhas
│   └── ui-behavior.md                # contrato de UI: rótulos, estados, acessibilidade
└── tasks.md             # Fase 2 (/speckit-tasks)
```

### Source Code (repository root)

```text
apps/chat-web/
├── Dockerfile                 # build Node → nginx:alpine não-root
├── nginx/default.conf.template# estáticos + proxy /api → ${ORCHESTRATOR_URL}
├── index.html
├── package.json / package-lock.json
├── vite.config.ts             # proxy de dev /api → ORCHESTRATOR_URL (padrão localhost:8000)
├── tsconfig*.json, eslint.config.js, .prettierrc
├── src/
│   ├── main.tsx, App.tsx
│   ├── api/
│   │   ├── schemas.ts          # zod: RespostaEstruturada, ProblemDetails, EspecialistaRegistrado
│   │   └── orchestratorClient.ts # enviarPergunta(), listarEspecialistas(), mapeamento de erros
│   ├── domain/
│   │   ├── agents.ts           # nomes amigáveis, rótulos de estado/categoria/status
│   │   ├── responder.ts        # regra "quem respondeu"
│   │   └── chatReducer.ts      # estado + ações; persistência em sessionStorage
│   ├── hooks/
│   │   ├── useChat.ts          # envio, retry, timeout, aviso de 10 s
│   │   └── useSpecialists.ts   # polling de disponibilidade
│   ├── components/
│   │   ├── NameGate.tsx, ChatHeader.tsx, MessageList.tsx, UserMessage.tsx,
│   │   ├── AssistantMessage.tsx, AgentBadges.tsx, ResponseDetails.tsx,
│   │   ├── ErrorMessage.tsx, Composer.tsx, TypingIndicator.tsx, SpecialistStatus.tsx
│   └── styles/app.css
└── tests/
    ├── unit/          # reducer, responder, agents, client (erros), schemas
    ├── contract/      # exemplos do orchestrator.openapi.yaml × schemas zod
    ├── integration/   # App completo com MSW: US1–US5, acessibilidade (vitest-axe)
    └── e2e/           # Playwright contra docker compose (smoke, opcional)
```

Alterações fora de `apps/chat-web/`: serviço `chat-web` no `docker-compose.yml`, alvos do
`Makefile`, README, `.gitignore`/`.dockerignore` e emenda da constituição.

**Structure Decision**: aplicação web separada em `apps/chat-web/` (os agentes Python ficam em
`services/`), sem alterar o código dos agentes — a integração é feita pelo proxy.

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| Segunda linguagem (TypeScript/React) além de Python | O cliente exigiu um projeto React para a interface de chat | Interface server-side em Python (ex.: Jinja/HTMX) não atende ao requisito explícito de React; a restrição de Python foi definida para os agentes |
| nginx como componente extra | Servir estáticos e fazer proxy de mesma origem com chave injetada no servidor | CORS no Orquestrador exporia a chave de API no navegador quando houver autenticação e exigiria mudar a 001 |
