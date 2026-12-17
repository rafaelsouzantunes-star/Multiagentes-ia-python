# Research — Frontend de Chat (002)

Decisões técnicas da Fase 0. Nenhum item permanece como NEEDS CLARIFICATION.

## R1. Base do projeto React

- **Decision**: React 19 + **TypeScript** (modo `strict`) com **Vite** como build/dev server, em
  `apps/chat-web/`. SPA sem roteamento (uma única tela).
- **Rationale**: o cliente exigiu React; TypeScript dá a mesma disciplina de tipos que o
  `mypy --strict` dá aos agentes (constituição, Quality Gates). Vite é o padrão atual para SPA
  React (CRA foi descontinuado), com build estático simples de servir e proxy de dev embutido.
- **Alternatives considered**: Next.js (SSR/rotas desnecessários — viola YAGNI e exigiria um
  servidor Node em produção); CRA (descontinuado); JavaScript puro (sem checagem de tipos).

## R2. Como o navegador chega ao Orquestrador (CORS × proxy)

- **Decision**: **mesma origem via proxy reverso**. Em produção (Docker), um **nginx** serve os
  arquivos estáticos e encaminha `/api/*` → `ORCHESTRATOR_URL` (padrão
  `http://orchestrator:8000`). Em desenvolvimento, o **proxy do Vite** faz o mesmo
  (`/api` → `http://localhost:8000`). O frontend usa sempre caminhos relativos (`/api/v1/...`).
- **Rationale**: dispensa CORS no Orquestrador (nenhuma mudança no contrato nem no código da
  001), permite **injetar `X-API-Key` no servidor** quando `ORCHESTRATOR_API_KEY` estiver
  definido (FR-024: nenhum segredo no navegador) e torna o endereço configurável por variável de
  ambiente (FR-023).
- **Alternatives considered**: habilitar CORS no FastAPI do Orquestrador (exigiria expor a chave
  no navegador quando houver autenticação e abrir a API a outras origens); BFF em Node (mais um
  serviço sem necessidade).

## R3. Estado da aplicação e persistência na sessão

- **Decision**: `useReducer` com um reducer puro (`chatReducer`) + persistência em
  **`sessionStorage`** (chave versionada `chat-web:v1`). Sem biblioteca de estado global.
- **Rationale**: o estado é pequeno (nome, mensagens, envio em andamento); um reducer puro é
  trivial de testar por unidade (TDD). `sessionStorage` cumpre FR-018 (sobrevive a recarregar a
  aba e some ao fechá-la).
- **Alternatives considered**: Redux/Zustand (desnecessário); `localStorage` (persiste além da
  sessão, contrariando FR-018); TanStack Query (útil para cache, mas o envio é uma ação única e a
  disponibilidade é um polling simples).

## R4. Validação das respostas da API

- **Decision**: **zod** para validar em tempo de execução as respostas do Orquestrador
  (`RespostaEstruturada`, `ProblemDetails`, `EspecialistaRegistrado[]`), com os tipos TypeScript
  derivados dos schemas (`z.infer`). Campos de enumeração aceitam valores desconhecidos
  (`string`) e caem em rótulo genérico (FR-012).
- **Rationale**: a constituição exige validar entradas externas por schema; respostas inválidas
  viram erro amigável em vez de quebrar a tela. Um **teste de contrato** valida os exemplos de
  `specs/001-multiagent-support-a2a/contracts/orchestrator.openapi.yaml` contra os schemas zod,
  detectando divergências se o contrato mudar.
- **Alternatives considered**: tipos gerados com `openapi-typescript` (só tipos estáticos, sem
  validação em runtime); confiar no backend sem validar.

## R5. Renderização segura do texto da resposta

- **Decision**: **react-markdown** (sem `rehype-raw`) para parágrafos, listas, negrito e itálico;
  HTML presente no texto é exibido como texto, nunca interpretado. Links abrem em nova aba com
  `rel="noopener noreferrer"`.
- **Rationale**: as respostas do modelo usam Markdown (ex.: `**Essencial**`, listas); o
  react-markdown não usa `dangerouslySetInnerHTML` e ignora HTML bruto por padrão (SC-007).
- **Alternatives considered**: exibir texto puro (perde listas/negrito vistos nos testes reais);
  `marked` + `DOMPurify` (mais peças e risco de configuração).

## R6. Cliente HTTP, tempo limite e correlação

- **Decision**: `fetch` nativo encapsulado em `api/orchestratorClient.ts` com `AbortController`
  (tempo limite de **60 s**, FR-014), cabeçalho `X-Correlation-ID` gerado por
  `crypto.randomUUID()` por pergunta (FR-005) e mapeamento de erros para tipos de falha de UI
  (`rede`, `tempo_esgotado`, `validacao`, `nao_autorizado`, `limite`, `indisponivel`,
  `erro_interno`, `resposta_invalida`).
- **Rationale**: nenhuma dependência extra; o mapeamento centralizado torna os cenários de
  falha (US3) testáveis por unidade.
- **Alternatives considered**: axios (sem ganho relevante).

## R7. Testes (TDD)

- **Decision**: **Vitest** + **React Testing Library** + **user-event** (jsdom) para unidade e
  componentes; **MSW** (Mock Service Worker) para simular o Orquestrador nos testes de
  integração da UI; **vitest-axe** para acessibilidade automatizada (SC-006); teste de contrato
  com os exemplos do OpenAPI da 001; smoke e2e com **Playwright** contra o Docker Compose
  (marcado, fora da suíte padrão).
- **Rationale**: espelha a estratégia da 001 (unidade + contrato + integração com dependência
  simulada + e2e opcional) e cumpre o Princípio V. MSW intercepta `fetch` real, então o cliente
  HTTP é testado de ponta a ponta sem rede.
- **Alternatives considered**: Jest (configuração extra com Vite); Cypress (mais pesado que
  Playwright para um smoke).

## R8. Qualidade de código

- **Decision**: **ESLint** (flat config, `typescript-eslint` strict + `eslint-plugin-react-hooks`
  + `eslint-plugin-jsx-a11y`) e **Prettier**; `tsc --noEmit` como typecheck. Integrados ao
  `Makefile` raiz (`lint`, `typecheck`, `test` passam a cobrir também o frontend).
- **Rationale**: equivalentes de Ruff/mypy no ecossistema TS, exigidos pelos Quality Gates.

## R9. Estilo e acessibilidade

- **Decision**: CSS puro com variáveis (tema claro, contraste AA), layout flex responsivo a partir
  de 360 px; região de mensagens com `role="log"` e `aria-live="polite"`; rótulos de estado com
  texto + ícone + cor (FR-008, FR-022).
- **Rationale**: uma tela só não justifica framework de CSS (YAGNI).
- **Alternatives considered**: Tailwind / bibliotecas de componentes (dependência e
  configuração sem ganho proporcional).

## R10. Empacotamento e execução

- **Decision**: Dockerfile multi-stage em `apps/chat-web/Dockerfile` (Node para build →
  `nginx:alpine` não-root servindo `dist/`, config por template com `envsubst`, `HEALTHCHECK`);
  novo serviço **`chat-web`** no `docker-compose.yml` publicando a porta **8080**, dependente do
  Orquestrador saudável. Com isso o sistema inteiro sobe com o mesmo comando (SC-008).
- **Rationale**: imagem final pequena, sem Node em produção, configuração 12-factor.

## R11. Disponibilidade dos especialistas

- **Decision**: polling de `GET /api/v1/especialistas` a cada 60 s e por botão "Atualizar";
  falha → estado "desconhecido" sem afetar o chat (FR-021).
- **Rationale**: o endpoint já existe na 001; o volume é desprezível.

## R12. Constituição

- **Decision**: propor emenda **MINOR (1.1.0)** à constituição adicionando a seção "Interface Web"
  (TypeScript/React permitido **somente** para clientes de interface sem lógica de agente; gates
  ESLint + `tsc --noEmit` + Vitest; sem segredos no navegador; consumo apenas da API REST do
  Orquestrador). Executada como primeira tarefa da implementação.
- **Rationale**: a restrição "Linguagem: Python 3.12" foi escrita para os agentes; a interface
  pedida pelo cliente não é um agente. Emendar é mais transparente que manter uma violação
  permanente.
