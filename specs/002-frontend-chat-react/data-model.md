# Data Model — Frontend de Chat (002)

Modelo do **estado da interface** (no navegador). Os dados de atendimento vêm da API do
Orquestrador e seguem `specs/001-multiagent-support-a2a/contracts/orchestrator.openapi.yaml`.

```mermaid
classDiagram
    class ChatState {
        +string|null nome
        +Mensagem[] mensagens
        +string|null pendente  // id da pergunta em andamento
        +int versao = 1
    }
    class MensagemUsuario {
        +string id
        +"usuario" tipo
        +string texto
        +string correlationId
        +ISODate enviadaEm
        +EstadoEnvio estado
    }
    class MensagemAtendimento {
        +string id
        +"atendimento" tipo
        +string perguntaId
        +RespostaEstruturada resposta
        +ISODate recebidaEm
    }
    class MensagemErro {
        +string id
        +"erro" tipo
        +string perguntaId
        +TipoFalha falha
        +string mensagem
        +string[] campos
        +string|null correlationId
    }
    class RespostaEstruturada {
        +uuid atendimento_id
        +uuid correlation_id
        +string categoria
        +string resposta
        +AgenteConsultado[] agentes
        +string status
        +string[] proximos_passos
        +ISODate respondido_em
    }
    class AgenteConsultado {
        +string agente
        +string|null skill_id
        +string|null task_id
        +string estado
        +int duracao_ms
    }
    class Especialista {
        +string|null nome
        +string base_url
        +string disponibilidade
        +string[] skills
        +ISODate|null ultima_verificacao
    }
    ChatState "1" *-- "0..n" MensagemUsuario
    ChatState "1" *-- "0..n" MensagemAtendimento
    ChatState "1" *-- "0..n" MensagemErro
    MensagemAtendimento --> MensagemUsuario : perguntaId
    MensagemErro --> MensagemUsuario : perguntaId
    MensagemAtendimento *-- RespostaEstruturada
    RespostaEstruturada *-- "1..n" AgenteConsultado
```

## Entidades

### ChatState (sessão)

| Campo | Regra |
|-------|-------|
| `nome` | `null` até ser informado; 1–100 caracteres após `trim()`, sem caracteres de controle (mesmas regras do Orquestrador) |
| `mensagens` | ordem cronológica; máximo de 200 mensagens mantidas (as mais antigas são descartadas) |
| `pendente` | id da `MensagemUsuario` em andamento; enquanto não nulo, o envio fica bloqueado (FR-004) |
| `versao` | versão do formato persistido; formato diferente → estado é descartado |

Persistência: `sessionStorage["chat-web:v1"]` após cada ação; ao carregar, mensagens com estado
`enviando` voltam como `erro` (`interrompida`), pois a requisição foi perdida com o recarregamento.

### MensagemUsuario

| Campo | Regra |
|-------|-------|
| `texto` | 1–2.000 caracteres após `trim()`; `\n`, `\t` permitidos; demais caracteres de controle bloqueados |
| `correlationId` | UUID v4 gerado no envio e enviado em `X-Correlation-ID` (FR-005) |
| `estado` | `enviando` → `respondida` \| `erro` (ver transições) |

### MensagemAtendimento

Envolve a `RespostaEstruturada` validada por zod. Campos de enumeração são tratados como `string`
para tolerar valores novos (FR-012); valores desconhecidos usam rótulo genérico.

### MensagemErro

| `falha` (TipoFalha) | Origem | Mensagem exibida (resumo) | Retry |
|---------------------|--------|---------------------------|-------|
| `validacao` | HTTP 422 | "Não foi possível enviar: {campo} inválido(a)." | não (editar) |
| `nao_autorizado` | HTTP 401/403 | "Acesso ao atendimento não autorizado." | sim |
| `limite` | HTTP 429 | "Muitas perguntas em sequência. Aguarde e tente de novo." | sim |
| `indisponivel` | HTTP 502/503/504 | "O atendimento está temporariamente indisponível." | sim |
| `erro_interno` | HTTP 500 / outros | "Ocorreu um erro inesperado." | sim |
| `tempo_esgotado` | sem resposta em 60 s | "O atendimento demorou mais que o esperado." | sim |
| `rede` | falha de conexão | "Sem conexão com o atendimento." | sim |
| `resposta_invalida` | 200 com corpo fora do schema | "Recebemos uma resposta inesperada." | sim |
| `interrompida` | página recarregada durante o envio | "O envio foi interrompido." | sim |

Mensagens completas em [contracts/ui-behavior.md](contracts/ui-behavior.md).

### Especialista (disponibilidade)

Espelha `EspecialistaRegistrado` da 001. Estado da consulta: `carregando` → `ok` | `desconhecido`
(falha na consulta). Atualização a cada 60 s e sob demanda (FR-021).

## Transições

```mermaid
stateDiagram-v2
    [*] --> SemNome
    SemNome --> Pronto: nome válido
    Pronto --> Enviando: enviar(pergunta válida)
    Enviando --> Pronto: resposta 200 válida → MensagemAtendimento
    Enviando --> Pronto: erro → MensagemErro
    Pronto --> Enviando: tentar novamente (mesmo texto, novo correlationId)
    Pronto --> Pronto: nova conversa (limpa mensagens, mantém nome)
    Pronto --> SemNome: trocar nome
```

Ações do reducer: `definirNome`, `trocarNome`, `enviar`, `receberResposta`, `receberErro`,
`tentarNovamente`, `novaConversa`, `restaurar`. Respostas cujo `perguntaId` não corresponde a
`pendente` são ignoradas (evita respostas fora de ordem/duplicadas).

## Regras de exibição

### Quem respondeu (FR-007) — `responder.ts`

1. `especialistas` = agentes ≠ `orquestrador`.
2. Se algum especialista tem estado `COMPLETED` → **respondido por** esses especialistas.
3. Senão, se algum especialista tem `REJECTED` **e** a categoria é `seguranca_informacao`,
   `comercial` ou `multipla` (recusa de pedido indevido) → respondido por esse especialista
   (recusa).
4. Senão → **respondido pelo Orquestrador** (inclui suporte geral, fora de escopo, especialista
   fora do domínio e falha/indisponibilidade de especialistas).
5. Os demais agentes aparecem como **consultados**, com seu estado.

### Rótulos

| Valor da API | Rótulo |
|--------------|--------|
| `orquestrador` | Atendimento (Orquestrador) |
| `security-agent` | Especialista em Segurança da Informação |
| `commercial-agent` | Especialista Comercial |
| outro | o próprio nome recebido |
| `DIRETO` / `COMPLETED` / `REJECTED` / `FAILED` / `INDISPONIVEL` / `CANCELED` / `SUBMITTED` / `WORKING` | Respondeu diretamente / Concluída / Recusada / Falhou / Indisponível / Cancelada / Pendente / Pendente |
| `suporte_geral` / `seguranca_informacao` / `comercial` / `multipla` / `fora_de_escopo` | Suporte geral / Segurança da informação / Comercial / Múltiplos assuntos / Fora de escopo |
| `concluido` / `parcial` / `falha` | (sem aviso) / Atendimento parcial / Atendimento não concluído |
