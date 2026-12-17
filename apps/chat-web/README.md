# chat-web — Interface de chat do atendimento multiagente

SPA em **React + TypeScript (Vite)** que conversa com o **Orquestrador** (feature 001) e mostra,
em cada resposta, **quais agentes responderam** (Orquestrador, Especialista em Segurança da
Informação, Especialista Comercial), o estado de cada um, o assunto, os próximos passos e os
detalhes do atendimento. Especificação: [`specs/002-frontend-chat-react`](../../specs/002-frontend-chat-react/).

## Arquitetura

```mermaid
flowchart LR
    B[Navegador] -->|"/  (estáticos)"| N[nginx :8080]
    B -->|"/api/*"| N
    N -->|"proxy /api/* → /*  (+ X-API-Key opcional)"| O[Orquestrador :8000]
```

- O navegador só fala com a própria origem: o **proxy** (nginx em produção, Vite em dev)
  encaminha `/api/*` ao Orquestrador. Não há CORS nem segredos no navegador.
- Respostas validadas com **zod**; texto renderizado com **react-markdown** (HTML do modelo
  nunca é interpretado); CSP restritiva no nginx.
- Estado em `useReducer` persistido em `sessionStorage` (some ao fechar a aba).

## Variáveis

| Variável               | Onde                        | Padrão                                               | Uso                                                    |
| ---------------------- | --------------------------- | ---------------------------------------------------- | ------------------------------------------------------ |
| `ORCHESTRATOR_URL`     | nginx (Docker) e Vite (dev) | `http://orchestrator:8000` / `http://localhost:8000` | destino do proxy `/api`                                |
| `ORCHESTRATOR_API_KEY` | nginx e Vite                | vazio                                                | se definido, o proxy envia `X-API-Key` ao Orquestrador |
| `CHAT_WEB_URL`         | Playwright                  | `http://localhost:8080`                              | alvo do smoke e2e                                      |

## Scripts

```bash
npm ci
npm run dev        # http://localhost:5173 (requer o Orquestrador em ORCHESTRATOR_URL)
npm run build      # gera dist/
npm run lint       # ESLint + Prettier
npm run typecheck  # tsc
npm test           # Vitest: unidade, contrato (OpenAPI da 001), integração com MSW, acessibilidade
npm run test:e2e   # Playwright contra a stack em execução (npx playwright install chromium)
```

## Docker

O serviço `chat-web` do `docker-compose.yml` raiz constrói esta pasta e publica a porta
**8080**: `docker compose up --build -d` e abrir http://localhost:8080.
