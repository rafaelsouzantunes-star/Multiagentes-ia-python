# Phase 1 — Data Model: Atendimento Multiagente (A2A)

**Feature**: `001-multiagent-support-a2a` | **Data**: 2026-12-10

Não há persistência na v1: todas as entidades são **modelos de mensagem** (schemas Pydantic)
trafegados entre cliente, Orquestrador e especialistas, ou **configuração** carregada na
inicialização. Campos da API pública usam nomes em português (contrato com o cliente);
identificadores de código ficam em inglês (constituição).

## Diagrama de entidades

```mermaid
classDiagram
    direction LR

    class SolicitacaoAtendimento {
        +str nome  [1..100]
        +str pergunta  [1..2000]
    }

    class RespostaEstruturada {
        +UUID atendimento_id
        +UUID correlation_id
        +str nome
        +str pergunta
        +Categoria categoria
        +str resposta
        +AgenteConsultado[] agentes
        +StatusAtendimento status
        +str[] proximos_passos
        +datetime respondido_em
    }

    class AgenteConsultado {
        +str agente
        +str skill_id?
        +str task_id?
        +EstadoTarefa estado
        +int duracao_ms
    }

    class ProblemDetails {
        +str type
        +str title
        +int status
        +str detail
        +str instance?
        +UUID correlation_id
        +ErroCampo[] errors?
    }

    class RoutingDecision {
        +Categoria categoria
        +str[] especialistas
        +str resposta_direta?
        +str justificativa
    }

    class AgentCard {
        +str name
        +str description
        +str version
        +AgentInterface[] supportedInterfaces
        +Capabilities capabilities
        +Skill[] skills
        +SecurityScheme securitySchemes
        +str[] defaultInputModes
        +str[] defaultOutputModes
    }

    class Skill {
        +str id
        +str name
        +str description
        +str[] tags
        +str[] examples
    }

    class SpecialistRegistryEntry {
        +str base_url
        +AgentCard card?
        +Disponibilidade estado
        +datetime ultima_verificacao
    }

    class TarefaDelegada {
        +str task_id
        +str context_id
        +str agente
        +EstadoTarefa estado
        +ConsultaEspecialista entrada
        +ResultadoEspecialista resultado?
        +int duracao_ms
    }

    class ConsultaEspecialista {
        +str pergunta
        +str nome_usuario
        +UUID correlation_id
    }

    class ResultadoEspecialista {
        +bool no_dominio
        +str resposta
        +str[] proximos_passos
        +Confianca confianca
    }

    class CatalogoComercial {
        +Produto[] produtos
        +CanalContato[] canais
    }

    SolicitacaoAtendimento --> RoutingDecision : classificada em
    RoutingDecision --> TarefaDelegada : gera 0..n
    TarefaDelegada --> ConsultaEspecialista : entrada
    TarefaDelegada --> ResultadoEspecialista : artefato
    RespostaEstruturada "1" *-- "1..n" AgenteConsultado
    SpecialistRegistryEntry --> AgentCard
    AgentCard "1" *-- "1..n" Skill
    TarefaDelegada ..> SpecialistRegistryEntry : destino
    CatalogoComercial ..> ResultadoEspecialista : fonte (comercial)
```

## Enumerações

| Enum | Valores | Uso |
|------|---------|-----|
| `Categoria` | `suporte_geral`, `seguranca_informacao`, `comercial`, `multipla`, `fora_de_escopo` | Classificação da pergunta (FR-007) |
| `StatusAtendimento` | `concluido`, `parcial`, `falha` | Resultado do atendimento (FR-003) |
| `EstadoTarefa` | `SUBMITTED`, `WORKING`, `COMPLETED`, `FAILED`, `CANCELED`, `REJECTED` (+ `DIRETO` para resposta do próprio Orquestrador, `INDISPONIVEL` quando a delegação nem chegou ao especialista) | Estado reportado por agente |
| `Confianca` | `alta`, `media`, `baixa` | Autoavaliação do especialista |
| `Disponibilidade` | `disponivel`, `indisponivel`, `desconhecido` | Registro de especialistas |

## Entidades — campos e regras

### SolicitacaoAtendimento (entrada do Orquestrador)

| Campo | Tipo | Obrig. | Regras |
|-------|------|--------|--------|
| `nome` | string | sim | `strip()`; 1–100 caracteres; sem caracteres de controle (FR-002) |
| `pergunta` | string | sim | `strip()`; 1–2000 caracteres; sem caracteres de controle exceto `\n`/`\t` |

Campos extras são rejeitados (`extra="forbid"`). Violações → `422` com `ProblemDetails`
e `errors[]` por campo; nenhuma chamada ao LLM (SC-005).

### RespostaEstruturada (saída do Orquestrador)

| Campo | Tipo | Regras |
|-------|------|--------|
| `atendimento_id` | UUID v4 | gerado pelo Orquestrador |
| `correlation_id` | UUID | recebido em `X-Correlation-ID` ou gerado |
| `nome`, `pergunta` | string | eco da entrada normalizada |
| `categoria` | `Categoria` | da `RoutingDecision` |
| `resposta` | string | texto final em pt-BR, personalizado com o nome (FR-005); 1–8000 caracteres |
| `agentes` | `AgenteConsultado[]` | ≥ 1 item; o Orquestrador aparece com `estado=DIRETO` quando responde sozinho |
| `status` | `StatusAtendimento` | ver regra de derivação abaixo |
| `proximos_passos` | string[] | 0–5 itens |
| `respondido_em` | datetime ISO-8601 UTC | |

**Derivação de `status`**:
- `concluido` — resposta direta, ou todas as tarefas delegadas em `COMPLETED`.
- `parcial` — ≥ 1 tarefa `COMPLETED` e ≥ 1 em `FAILED`/`INDISPONIVEL`/timeout; ou fallback
  de roteamento.
- `falha` — nenhuma tarefa útil (todas falharam / especialista único indisponível). Ainda
  assim HTTP 200 com mensagem amigável e próximos passos (SC-001).
- `REJECTED` pelo especialista por pedido malicioso → `concluido` com resposta de recusa
  educada; por fora do domínio → Orquestrador responde como suporte geral.

### ProblemDetails (erro padronizado — RFC 9457/7807, todos os agentes)

| Campo | Tipo | Regras |
|-------|------|--------|
| `type` | URI | ex.: `https://errors.multiagentes.local/validation` |
| `title` | string | resumo curto |
| `status` | int | código HTTP |
| `detail` | string | mensagem ao usuário, sem detalhes internos (FR-004) |
| `instance` | string | caminho da requisição |
| `correlation_id` | UUID | |
| `errors` | `{campo, mensagem}[]` | apenas em erros de validação |

Content-Type `application/problem+json`. Tipos: `validation` (422), `unauthorized` (401),
`not-found` (404), `rate-limited` (429), `internal` (500), `upstream-unavailable` (503).

### RoutingDecision (saída estruturada do LLM no Orquestrador — interna)

| Campo | Tipo | Regras |
|-------|------|--------|
| `categoria` | `Categoria` | |
| `especialistas` | string[] | nomes de agentes do registro; vazio se `suporte_geral`/`fora_de_escopo`; ≥ 2 se `multipla` |
| `resposta_direta` | string? | obrigatória quando `especialistas` vazio |
| `justificativa` | string | ≤ 300 caracteres; apenas para log |

Validação pós-LLM: agentes citados devem existir **e** estar `disponivel` no registro; caso
contrário são marcados `INDISPONIVEL` sem chamada.

### AgentCard / Skill (publicados pelos especialistas — A2A v1.0)

Estrutura completa e exemplos em [`contracts/agent-card.schema.json`](contracts/agent-card.schema.json),
[`contracts/security-agent.agent-card.json`](contracts/security-agent.agent-card.json) e
[`contracts/commercial-agent.agent-card.json`](contracts/commercial-agent.agent-card.json).
Regras: `skills` ≥ 1; cada skill com `id` único, `description` ≥ 20 caracteres e ≥ 2
`examples` (usados no prompt de roteamento); `version` em SemVer e incrementada a cada
mudança de contrato.

### SpecialistRegistryEntry (estado em memória do Orquestrador)

Transições:

```mermaid
stateDiagram-v2
    [*] --> desconhecido
    desconhecido --> disponivel : card obtido e válido
    desconhecido --> indisponivel : erro/timeout/card inválido
    disponivel --> indisponivel : falha de conexão em delegação ou refresh
    indisponivel --> disponivel : refresh periódico OK
```

### TarefaDelegada (Task A2A)

Ciclo de vida, conforme A2A v1.0 (subconjunto usado):

```mermaid
stateDiagram-v2
    [*] --> SUBMITTED : SendMessage recebido
    SUBMITTED --> WORKING : executor iniciou
    SUBMITTED --> REJECTED : fora do domínio / pedido malicioso
    WORKING --> COMPLETED : artefato resposta-especialista emitido
    WORKING --> REJECTED : modelo sinaliza no_dominio=false
    WORKING --> FAILED : erro do LLM / saída inválida
    WORKING --> CANCELED : cancelamento (timeout do Orquestrador)
    COMPLETED --> [*]
    FAILED --> [*]
    REJECTED --> [*]
    CANCELED --> [*]
```

`INPUT_REQUIRED` e `AUTH_REQUIRED` não são usados na v1 (atendimento single-turn).

### ConsultaEspecialista (entrada da Task) e ResultadoEspecialista (artefato)

Formato das mensagens em [`contracts/a2a-protocol.md`](contracts/a2a-protocol.md).

| ResultadoEspecialista | Tipo | Regras |
|-----------------------|------|--------|
| `no_dominio` | bool | `false` → task `REJECTED` |
| `resposta` | string | 1–6000 caracteres, pt-BR |
| `proximos_passos` | string[] | 0–5 |
| `confianca` | `Confianca` | |

### CatalogoComercial (configuração do Especialista Comercial)

```yaml
produtos:
  - id: erp-nexus            # slug único
    nome: string
    descricao: string
    publico_alvo: string
    planos:
      - nome: string
        modalidade: assinatura_mensal | assinatura_anual | licenca_perpetua | sob_consulta
        preco: decimal | null # null => "sob consulta"; o agente NUNCA estima
        moeda: BRL
        inclui: [string]
canais:
  - tipo: email | telefone | formulario | demonstracao
    valor: string
```

Validado na inicialização; catálogo inválido → `/ready` retorna 503.

## Configuração (variáveis de ambiente)

| Variável | Serviço | Padrão | Descrição |
|----------|---------|--------|-----------|
| `OPENAI_API_KEY` | todos | — (obrigatória) | credencial OpenAI |
| `OPENAI_MODEL` | todos | `chatgpt-6-luna` | identificador do modelo |
| `OPENAI_TIMEOUT_SECONDS` | todos | `20` | |
| `OPENAI_MAX_RETRIES` | todos | `2` | backoff em 429/5xx |
| `OPENAI_TEMPERATURE` | todos | `0.2` | |
| `OPENAI_MAX_OUTPUT_TOKENS` | todos | `1200` | |
| `LOG_LEVEL` | todos | `INFO` | |
| `PUBLIC_BASE_URL` | especialistas | `http://<serviço>:<porta>` | URL anunciada no Agent Card |
| `A2A_API_KEY` | especialistas | — (obrigatória) | chave aceita em `X-API-Key` |
| `CATALOG_PATH` | comercial | `/app/data/catalogo.yaml` | |
| `SPECIALIST_URLS` | orquestrador | `http://security-agent:8001,http://commercial-agent:8002` | |
| `SECURITY_AGENT_API_KEY`, `COMMERCIAL_AGENT_API_KEY` | orquestrador | — | chaves A2A por especialista (mapeadas pelo `name` do card) |
| `A2A_TIMEOUT_SECONDS` | orquestrador | `15` | |
| `A2A_MAX_RETRIES` | orquestrador | `2` | |
| `AGENT_CARD_REFRESH_SECONDS` | orquestrador | `60` | |
| `REQUEST_DEADLINE_SECONDS` | orquestrador | `30` | |
| `ORCHESTRATOR_API_KEY` | orquestrador | vazio (desligado) | opcional |
