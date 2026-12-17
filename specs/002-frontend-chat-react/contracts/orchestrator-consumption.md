# Contrato de consumo da API do Orquestrador

A SPA consome **somente** os endpoints abaixo, definidos em
[`orchestrator.openapi.yaml`](../../001-multiagent-support-a2a/contracts/orchestrator.openapi.yaml).
O contrato da 001 **não muda**. Todas as chamadas usam caminhos relativos com prefixo `/api`,
removido pelo proxy (nginx em produção, Vite em desenvolvimento).

| Navegador | Proxy encaminha para | Uso |
|-----------|----------------------|-----|
| `POST /api/v1/atendimentos` | `${ORCHESTRATOR_URL}/v1/atendimentos` | enviar pergunta (US1–US4) |
| `GET /api/v1/especialistas` | `${ORCHESTRATOR_URL}/v1/especialistas` | disponibilidade (US5) |

## Proxy

- `ORCHESTRATOR_URL`: padrão `http://orchestrator:8000` (Compose) / `http://localhost:8000` (dev).
- `ORCHESTRATOR_API_KEY` (opcional): se definido, o proxy adiciona `X-API-Key` a toda requisição
  `/api/*`. O navegador **nunca** recebe nem envia a chave.
- `proxy_read_timeout` ≥ 65 s (acima do tempo limite de 60 s do cliente e do prazo de 30 s do
  Orquestrador).
- Logs de acesso do proxy não registram corpo de requisição (sem nome/pergunta).

## `POST /api/v1/atendimentos`

Requisição:

```http
POST /api/v1/atendimentos
Content-Type: application/json
X-Correlation-ID: 3f6c0d1e-6a0b-4c1f-9e7a-1b2c3d4e5f60

{"nome": "Maria", "pergunta": "Como redefino minha senha do portal?"}
```

- `nome` e `pergunta` vão após `trim()`; a SPA valida os mesmos limites do contrato
  (1–100 / 1–2.000) antes de enviar.
- `X-Correlation-ID`: UUID v4 novo por envio (inclusive em "tentar novamente").
- Tempo limite do cliente: 60 s (`AbortController`).

Respostas e tratamento:

| HTTP | Corpo | Validação | Resultado na UI |
|------|-------|-----------|-----------------|
| 200 | `RespostaEstruturada` | zod; `categoria`, `status`, `estado` aceitos como texto livre | `MensagemAtendimento` |
| 200 | fora do schema | falha zod | erro `resposta_invalida` |
| 401 / 403 | `ProblemDetails` | — | erro `nao_autorizado` |
| 422 | `ProblemDetails` com `errors[{campo, mensagem}]` | zod (tolerante) | erro `validacao`, campos destacados |
| 429 | `ProblemDetails` | — | erro `limite` |
| 500 | `ProblemDetails` | — | erro `erro_interno` |
| 502 / 503 / 504 | `ProblemDetails` ou corpo do proxy | — | erro `indisponivel` |
| — | rede/abort | — | erro `rede` / `tempo_esgotado` |

O `correlation_id` do `ProblemDetails` (quando houver) é guardado na `MensagemErro` para suporte.
O `detail` do servidor **não** é exibido literalmente (pode conter termos técnicos); a UI usa as
mensagens próprias de [ui-behavior.md](ui-behavior.md).

## `GET /api/v1/especialistas`

Resposta 200: `EspecialistaRegistrado[]` (`nome`, `base_url`, `versao`, `disponibilidade`,
`skills`, `ultima_verificacao`). Qualquer erro ou corpo inválido → disponibilidade
"desconhecida" para todos, sem mensagem na conversa.

## Verificação de contrato

`tests/contract/` carrega o OpenAPI da 001 e valida contra os schemas zod da SPA:

1. o `example` de `RespostaEstruturada`;
2. os enums `Categoria`, `StatusAtendimento` e `EstadoAgente` — todos têm rótulo definido;
3. os campos obrigatórios de `RespostaEstruturada`, `ProblemDetails` e
   `EspecialistaRegistrado` estão presentes nos schemas zod.
