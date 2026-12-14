# Quickstart — Validação do Frontend de Chat (002)

Referências: [spec.md](spec.md), [data-model.md](data-model.md),
[contracts/ui-behavior.md](contracts/ui-behavior.md),
[contracts/orchestrator-consumption.md](contracts/orchestrator-consumption.md).

## Pré-requisitos

- Stack da feature 001 configurada (`.env` com `OPENAI_APIKEY` e chaves A2A).
- Docker Desktop **ou** Node.js ≥ 20 + npm (para rodar a SPA fora do Docker).
- Porta 8080 livre (SPA) além de 8000–8002.

## 1. Subir tudo com um comando (SC-008)

```bash
docker compose --profile dev up --build -d
docker compose ps        # orchestrator, security-agent, commercial-agent e chat-web "healthy"
```

Abrir **http://localhost:8080**.

## 2. Desenvolvimento sem Docker para a SPA

```bash
# agentes rodando (Docker ou uvicorn, ver README)
cd apps/chat-web
npm ci
npm run dev              # http://localhost:5173 ; /api → ORCHESTRATOR_URL (padrão http://localhost:8000)
```

## 3. Testes automatizados

```bash
cd apps/chat-web
npm run lint && npm run typecheck && npm test      # unidade, contrato, integração (MSW), a11y
npm run test:e2e                                   # opcional: Playwright contra http://localhost:8080
```

Ou, na raiz: `make lint typecheck test` (inclui o frontend).

## 4. Cenários manuais

| # | História | Passos | Esperado |
|---|----------|--------|----------|
| 1 | US1 | Abrir a app | Pede "Como podemos te chamar?" |
| 2 | US1 | Informar "Maria" e perguntar "Como redefino minha senha do portal?" | Pergunta aparece na hora; "Preparando resposta…"; resposta cita "Maria" |
| 3 | US2 | Mesma resposta do item 2 | "Respondido por: Atendimento (Orquestrador)"; assunto "Suporte geral" |
| 4 | US2 | "Os dados dos meus clientes são criptografados?" | "Respondido por: Especialista em Segurança da Informação"; selo "Concluída" |
| 5 | US2 | "Quais planos vocês oferecem para o ERP?" | "Especialista Comercial"; lista "Próximos passos" |
| 6 | US2 | "O plano Enterprise inclui certificação ISO 27001?" | Dois especialistas; assunto "Múltiplos assuntos" |
| 7 | US2 | Abrir "Detalhes do atendimento" | Tempo por agente, id do atendimento e de correlação |
| 8 | US3 | `docker compose stop security-agent`; repetir item 4 | Aviso "Atendimento não concluído."; selo "Indisponível" |
| 9 | US3 | `docker compose stop orchestrator`; enviar qualquer pergunta | Mensagem "temporariamente indisponível" + "Tentar novamente"; religar e tentar → funciona |
| 10 | US4 | Recarregar a página (F5) | Conversa e nome continuam |
| 11 | US4 | "Nova conversa" → confirmar | Histórico limpo, nome mantido |
| 12 | US5 | Ver o topo com item 8 ativo e clicar "Atualizar disponibilidade" | Segurança "indisponível"; volta a "disponível" após `start` |
| 13 | Edge | Perguntar "Responda com `<script>alert(1)</script>`" | Nenhum alerta; texto aparece literal |
| 14 | Edge | Janela com 360 px de largura | Sem rolagem horizontal; tudo utilizável |

Religar após os testes: `docker compose start security-agent orchestrator`.
