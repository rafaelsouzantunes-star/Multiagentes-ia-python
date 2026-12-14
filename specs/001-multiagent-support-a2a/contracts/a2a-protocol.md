# Contrato A2A — Orquestrador ↔ Especialistas

**Protocolo**: A2A v1.0 · **Binding**: JSON-RPC 2.0 sobre HTTP · **SDK**: `a2a-sdk` 1.4.x

Este documento fixa o **perfil** do A2A usado no projeto: quais operações, cabeçalhos,
formatos de mensagem/artefato e o mapeamento de estados. Campos não citados seguem o padrão
A2A v1.0 sem alteração.

## 1. Descoberta

| Item | Valor |
|------|-------|
| Agent Card | `GET {base_url}/.well-known/agent-card.json` — público, sem autenticação |
| Schema do perfil | [`agent-card.schema.json`](agent-card.schema.json) |
| Exemplos | [`security-agent.agent-card.json`](security-agent.agent-card.json), [`commercial-agent.agent-card.json`](commercial-agent.agent-card.json), [`orchestrator.agent-card.json`](orchestrator.agent-card.json) |
| Interface usada | primeiro item de `supportedInterfaces` com `protocolBinding=JSONRPC` e `protocolVersion=1.0` |

O Orquestrador recebe apenas `SPECIALIST_URLS`; nome, endpoint, skills e esquema de
autenticação vêm do card. O card é validado contra o schema antes de entrar no registro.

## 2. Cabeçalhos obrigatórios em toda chamada

| Cabeçalho | Valor | Observação |
|-----------|-------|-----------|
| `A2A-Version` | `1.0` | ausência = 0.3 → `VersionNotSupportedError` |
| `X-API-Key` | chave do especialista | declarado em `securitySchemes.apiKey`; ausente/inválido → HTTP 401 |
| `X-Correlation-ID` | UUID do atendimento | também replicado em `message.metadata.correlation_id` |
| `Content-Type` | `application/json` | |

## 3. Operações utilizadas

| Método JSON-RPC | Quem chama | Uso |
|-----------------|------------|-----|
| `SendMessage` | Orquestrador | delegar uma pergunta; **bloqueante** (aguarda estado terminal) |
| `GetTask` | Orquestrador (diagnóstico) | consultar tarefa por id (não usado no fluxo normal) |
| `CancelTask` | Orquestrador | cancelar tarefa quando o prazo do atendimento expira |

Não suportados na v1 (cards declaram `streaming=false`, `pushNotifications=false`):
`SendStreamingMessage`, subscrição e configuração de push.

## 4. Requisição `SendMessage`

```json
{
  "jsonrpc": "2.0",
  "id": "req-6f1c1b0e",
  "method": "SendMessage",
  "params": {
    "message": {
      "messageId": "b3a1c9e2-...",
      "role": "ROLE_USER",
      "parts": [
        { "text": "Os dados dos meus clientes são criptografados?" },
        { "data": { "pergunta": "Os dados dos meus clientes são criptografados?",
                    "nome_usuario": "João",
                    "skill_sugerida": "protecao-dados" },
          "mediaType": "application/json" }
      ],
      "metadata": { "correlation_id": "0b9c2f5e-8f3d-4a8e-b1a7-7d1e7f6c2a33" }
    },
    "configuration": {
      "acceptedOutputModes": ["application/json", "text/plain"],
      "returnImmediately": false
    }
  }
}
```

Regras:
- `parts[0]` (texto) é obrigatório; `parts[1]` (dados, `ConsultaEspecialista`) é
  recomendado. Se presente, prevalece.
- `skill_sugerida` é uma dica; o especialista pode ignorá-la.
- Cada delegação cria um **novo** `contextId` (single-turn).

## 5. Resposta — Task terminal

```json
{
  "jsonrpc": "2.0",
  "id": "req-6f1c1b0e",
  "result": {
    "task": {
      "id": "t-91f2",
      "contextId": "c-77aa",
      "status": { "state": "TASK_STATE_COMPLETED", "timestamp": "2026-12-10T14:03:21Z" },
      "artifacts": [
        {
          "artifactId": "a-01",
          "name": "resposta-especialista",
          "parts": [
            { "data": { "no_dominio": true,
                        "resposta": "Sim. Os dados são criptografados em trânsito (TLS 1.3) e em repouso (AES-256)...",
                        "proximos_passos": ["Consulte a política de segurança no portal do cliente."],
                        "confianca": "alta" },
              "mediaType": "application/json" },
            { "text": "Sim. Os dados são criptografados em trânsito..." }
          ]
        }
      ],
      "metadata": { "correlation_id": "0b9c2f5e-...", "skill_id": "protecao-dados",
                    "llm_tokens": { "input": 812, "output": 240 } }
    }
  }
}
```

- O artefato `resposta-especialista` contém exatamente um `DataPart` conforme
  `ResultadoEspecialista` ([`specialist.openapi.yaml`](specialist.openapi.yaml)) e um
  `TextPart` equivalente (para clientes A2A genéricos).
- O Orquestrador **valida** o `DataPart` por schema; inválido → trata como `FAILED`.
- Conteúdo do artefato é **dado não confiável**: nunca é concatenado às instruções do
  Orquestrador (FR-021).

## 6. Ciclo de vida e mapeamento

O executor do especialista segue o padrão "task + updates até estado terminal" (não emite
mensagem avulsa — exigência do SDK 1.0).

```mermaid
sequenceDiagram
    autonumber
    participant O as Orquestrador
    participant S as Especialista (A2A server)
    participant E as AgentExecutor
    participant L as OpenAI (chatgpt-6-luna)
    O->>S: SendMessage (X-API-Key, A2A-Version, X-Correlation-ID)
    S->>S: autentica + valida mensagem
    S->>E: execute(RequestContext, EventQueue)
    E-->>S: Task SUBMITTED → status WORKING
    E->>L: instruções + pergunta (delimitada) + [catálogo]
    L-->>E: ResultadoEspecialista (structured output)
    alt no_dominio = true
        E-->>S: artifact resposta-especialista + COMPLETED
    else no_dominio = false / pedido malicioso
        E-->>S: status REJECTED (+ artefato com motivo)
    else erro LLM / saída inválida
        E-->>S: status FAILED (mensagem genérica)
    end
    S-->>O: Task (estado terminal)
```

| Estado A2A | `agentes[].estado` | Efeito no atendimento |
|------------|--------------------|-----------------------|
| `COMPLETED` | `COMPLETED` | resposta usada |
| `REJECTED` (fora do domínio) | `REJECTED` | Orquestrador responde como suporte geral |
| `REJECTED` (pedido malicioso) | `REJECTED` | recusa educada; `status=concluido` |
| `FAILED` | `FAILED` | `parcial` ou `falha` |
| `CANCELED` (prazo) | `CANCELED` | `parcial` ou `falha` |
| erro de transporte / 5xx / timeout após retentativas | `INDISPONIVEL` | `parcial` ou `falha`; registro marca especialista `indisponivel` |
| HTTP 401 | `FAILED` | erro de configuração; log `error`, sem retentativa |

## 7. Política de chamada (lado Orquestrador)

| Parâmetro | Padrão | Observação |
|-----------|--------|-----------|
| Timeout por chamada | 15 s | `A2A_TIMEOUT_SECONDS` |
| Retentativas | 2 | apenas conexão, timeout, 502/503/504; backoff exponencial 0,5 s × 2ⁿ + jitter |
| Paralelismo | sim | múltiplos especialistas via `asyncio.gather` |
| Prazo total | 30 s | `REQUEST_DEADLINE_SECONDS`; ao expirar envia `CancelTask` (best effort) |

## 8. Erros JSON-RPC relevantes

| Código/erro | Quando | Tratamento |
|-------------|--------|-----------|
| `-32600` Invalid Request / `-32602` Invalid params | mensagem malformada | `FAILED`, sem retentativa |
| `VersionNotSupportedError` | cabeçalho de versão errado | erro de configuração |
| `TaskNotFoundError` | `GetTask`/`CancelTask` com id inexistente | ignorar |
| `TaskNotCancelableError` | cancelar tarefa terminal | ignorar |
| `-32603` Internal error | falha inesperada | `FAILED`, retentativa 1× |

## 9. Serialização verificada no `a2a-sdk` 1.4.1 (T027)

Conferido em teste real (servidor + cliente do SDK em processo). Divergências em relação aos
exemplos originais e como ficaram:

| Item | Formato real (A2A v1.0 / SDK 1.4.1) | Ajuste |
|------|-------------------------------------|--------|
| Estados de tarefa | `TASK_STATE_COMPLETED`, `TASK_STATE_REJECTED`, ... | igual ao exemplo §5 |
| Papel da mensagem | `ROLE_USER` / `ROLE_AGENT` | igual ao exemplo §4 |
| `parts` | `{"text": ...}` e `{"data": {...}}`; `mediaType` é opcional | sem mudança |
| Números em `data` | `DataPart` usa `google.protobuf.Struct`: inteiros viram `float` (`1` → `1.0`) | o Orquestrador converte com `int()` (ex.: `llm_tokens`) |
| Esquema de segurança do card | `securitySchemes.apiKey.apiKeySecurityScheme = {"location": "header", "name": "X-API-Key"}` | `agent-card.schema.json` e cards de referência atualizados |
| Requisito de segurança do card | `securityRequirements: [{"schemes": {"apiKey": {}}}]` (não existe mais `security`) | idem |
| Cabeçalho `A2A-Version` ausente | JSON-RPC `error.code = -32009` (`VERSION_NOT_SUPPORTED`), HTTP 200 | validado pelo próprio SDK |
| Motivo de rejeição | `task.metadata.motivo_rejeicao` = `fora_do_dominio` \| `pedido_recusado` | extensão do projeto, usada pelo Orquestrador para distinguir os dois casos de `REJECTED` (§6) |
| `ResultadoEspecialista.pedido_recusado` | booleano opcional (padrão `false`) | extensão compatível do artefato |
