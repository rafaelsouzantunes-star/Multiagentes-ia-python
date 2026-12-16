<!--
SYNC IMPACT REPORT
==================
Versão: 1.0.1 → 1.1.0 (2026-12-14)
Tipo de bump: MINOR — nova seção "Interface Web" (feature 002, frontend de chat em React).
- A restrição "Linguagem: Python 3.12" passa a valer explicitamente para os agentes; clientes
  de interface podem usar TypeScript/React, com gates equivalentes (ESLint, tsc, Vitest).
- Princípios I–VIII inalterados. Nenhuma mudança de contrato dos agentes.
- Templates dependentes: sem alteração necessária.

Versão: 1.0.0 → 1.0.1 (2026-12-14)
Tipo de bump: PATCH — esclarecimento, sem mudança de princípio.
- Princípio IV: confirmado que o identificador do modelo aceito pela API da OpenAI é
  `gpt-6-luna` (chamada real bem-sucedida em 2026-12-14). A grafia `chatgpt-6-luna`, usada
  no pedido original da feature 001, refere-se ao mesmo modelo e não deve ser usada como
  valor de `OPENAI_MODEL`. Documentos da feature 001 alinhados.
- O modelo não aceita o parâmetro `temperature`; o cliente de integração o omite
  automaticamente (permanece configurável para outros modelos).

Histórico anterior:
Versão: (template não preenchido) → 1.0.0
Tipo de bump: MAJOR inicial — primeira ratificação da constituição do projeto.

Princípios definidos (placeholders → títulos):
- [PRINCIPLE_1_NAME] → I. Arquitetura de Agentes: 1 Orquestrador + 2 Especialistas
- [PRINCIPLE_2_NAME] → II. API REST com Contrato OpenAPI/Swagger
- [PRINCIPLE_3_NAME] → III. Comunicação Exclusiva via Protocolo A2A
- [PRINCIPLE_4_NAME] → IV. Integração Centralizada com OpenAI (gpt-6-luna)
- [PRINCIPLE_5_NAME] → V. Testes Primeiro e Testes de Contrato (INEGOCIÁVEL)
- (novo) → VI. Observabilidade e Rastreabilidade
- (novo) → VII. Segurança e Gestão de Segredos
- (novo) → VIII. Simplicidade e Independência de Deploy

Seções adicionadas:
- Restrições Técnicas e Stack (antes [SECTION_2_NAME])
- Fluxo de Desenvolvimento e Quality Gates (antes [SECTION_3_NAME])
- Governança

Seções removidas: nenhuma.

Templates dependentes: não modificados por este comando (leem a constituição em tempo de execução).
  ⚠ Revisar manualmente: .specify/templates/plan-template.md ("Constitution Check"),
    spec-template.md e tasks-template.md quanto ao alinhamento com os princípios I–VIII.

TODOs pendentes:
- Domínios dos dois agentes especialistas não foram definidos; devem ser definidos em /speckit-specify.
-->

# Multiagentes IA Python Constitution

## Core Principles

### I. Arquitetura de Agentes: 1 Orquestrador + 2 Especialistas

O sistema MUST ser composto por exatamente três agentes de IA: **um Agente Orquestrador** e
**dois Agentes Especialistas**.

- O Orquestrador é o único ponto de entrada para requisições de clientes externos. Ele MUST
  interpretar a solicitação, decompor a tarefa, decidir qual(is) especialista(s) acionar,
  delegar via A2A e consolidar a resposta final.
- Cada Especialista MUST ter um domínio de responsabilidade único, explícito e não sobreposto
  ao do outro especialista. Especialistas MUST NOT orquestrar outros agentes nem chamar uns aos
  outros diretamente; toda coordenação passa pelo Orquestrador.
- Cada agente MUST ser um serviço independente (processo próprio, porta própria, configuração
  própria), podendo ser iniciado, testado e implantado isoladamente.
- Adicionar ou remover agentes é uma mudança arquitetural e exige emenda desta constituição.

**Justificativa**: fronteiras claras de responsabilidade reduzem acoplamento, facilitam
testes isolados e tornam o fluxo de decisão auditável.

### II. API REST com Contrato OpenAPI/Swagger

Todos os agentes MUST ser implementados em **Python** e expor suas capacidades via **API REST**
documentada com **OpenAPI 3.x / Swagger UI**.

- Cada agente MUST publicar sua especificação OpenAPI (ex.: `/openapi.json`) e uma interface
  Swagger navegável (ex.: `/docs`).
- Todo endpoint MUST declarar schemas tipados de requisição e resposta, códigos de status e
  modelos de erro. Endpoints sem schema documentado MUST NOT ser mesclados.
- Cada agente MUST expor um endpoint de saúde (ex.: `GET /health`) e de prontidão
  (ex.: `GET /ready`).
- Erros MUST seguir um formato padronizado e consistente entre os três agentes
  (ex.: RFC 7807 Problem Details).
- APIs públicas MUST ser versionadas (ex.: prefixo `/v1`); mudanças incompatíveis exigem nova
  versão maior.

**Justificativa**: o contrato OpenAPI é a fonte da verdade para integração, testes de contrato
e documentação viva.

### III. Comunicação Exclusiva via Protocolo A2A

Toda comunicação entre agentes MUST usar o protocolo **A2A (Agent2Agent)**.

- Cada agente MUST publicar seu **Agent Card** (ex.: `/.well-known/agent.json`) descrevendo
  nome, versão, endpoint, habilidades (skills), formatos de entrada/saída e requisitos de
  autenticação.
- O Orquestrador MUST descobrir as capacidades dos especialistas por meio de seus Agent Cards,
  e não por conhecimento codificado de forma rígida sobre sua implementação interna.
- A troca de mensagens MUST seguir o modelo de **tarefas (tasks)** do A2A, com ciclo de vida
  explícito (ex.: submitted → working → completed / failed / canceled) e mensagens/artefatos
  estruturados.
- Chamadas diretas a funções internas, bancos de dados compartilhados ou filas ad hoc entre
  agentes MUST NOT ser usadas como canal de comunicação entre agentes.
- Toda chamada A2A MUST ter timeout configurado, política de retentativa com backoff para
  falhas transitórias e tratamento explícito de falha do especialista no Orquestrador.
- A API REST/Swagger (Princípio II) atende clientes e operação; o A2A atende a colaboração
  agente-a-agente. Ambos coexistem e MUST ser documentados.

**Justificativa**: um protocolo padrão aberto garante interoperabilidade, desacoplamento e
permite substituir ou evoluir agentes sem reescrever os demais.

### IV. Integração Centralizada com OpenAI (gpt-6-luna)

Todos os agentes MUST usar a **API da OpenAI** com o modelo **`gpt-6-luna`** para raciocínio
e geração.

> Esclarecimento (1.0.1): `gpt-6-luna` é o identificador confirmado na API. Referências a
> `chatgpt-6-luna` em pedidos de negócio designam o mesmo modelo.

- O identificador do modelo, a chave de API e parâmetros (temperatura, max tokens, timeout)
  MUST ser configuráveis via variáveis de ambiente; MUST NOT ser fixados no código.
- O acesso à OpenAI MUST ser encapsulado em uma camada/cliente de integração única por agente
  (ou compartilhada como biblioteca), de modo que a lógica de negócio não dependa diretamente
  do SDK.
- Prompts de sistema de cada agente MUST ser versionados e mantidos fora da lógica de
  controle (ex.: arquivos de prompt ou módulos dedicados).
- Chamadas à OpenAI MUST ter timeout, retentativa com backoff para erros 429/5xx e registro
  de consumo de tokens.
- Saídas do modelo que alimentam outros agentes ou respostas estruturadas MUST ser validadas
  contra schema antes do uso.
- Testes automatizados MUST NOT depender da API real da OpenAI; MUST usar mocks/fakes do
  cliente de integração. Testes contra a API real são opcionais e explicitamente marcados.

**Justificativa**: centralizar e parametrizar a integração com o LLM controla custo,
facilita troca de modelo e torna o sistema testável de forma determinística.

### V. Testes Primeiro e Testes de Contrato (INEGOCIÁVEL)

- TDD é obrigatório: testes escritos → aprovados → falhando → implementação → refatoração.
- Cada agente MUST ter testes unitários da sua lógica e testes de contrato da sua API REST
  (validados contra o OpenAPI publicado).
- MUST existir testes de contrato A2A: validação do Agent Card e do ciclo de vida das tarefas
  entre Orquestrador e cada Especialista.
- MUST existir ao menos um teste de integração ponta a ponta: cliente → Orquestrador →
  Especialista(s) → resposta consolidada, com a OpenAI simulada.
- Cenários de falha (especialista indisponível, timeout, resposta inválida do modelo) MUST
  ser cobertos por testes.

**Justificativa**: em sistemas distribuídos com componentes não determinísticos (LLM),
contratos testados são a única garantia confiável de que os agentes continuam interoperando.

### VI. Observabilidade e Rastreabilidade

- Todos os agentes MUST emitir logs estruturados (JSON) com nível, agente, timestamp e
  identificador de correlação.
- Um **correlation/trace ID** MUST ser propagado do cliente, pelo Orquestrador, até os
  Especialistas em toda chamada A2A, permitindo reconstruir uma requisição completa.
- MUST ser registrados: delegações do Orquestrador, estado das tarefas A2A, latência e
  consumo de tokens das chamadas à OpenAI.
- Conteúdo sensível (chaves, dados pessoais) MUST NOT aparecer em logs.

**Justificativa**: depurar decisões de múltiplos agentes exige rastrear cada passo da
cadeia de delegação.

### VII. Segurança e Gestão de Segredos

- Segredos (ex.: `OPENAI_API_KEY`) MUST ser fornecidos por variáveis de ambiente ou cofre
  de segredos e MUST NOT ser versionados; um `.env.example` sem valores reais MUST existir.
- A comunicação A2A entre agentes MUST ser autenticada conforme declarado no Agent Card
  (ex.: API key ou bearer token).
- Toda entrada externa MUST ser validada por schema antes de chegar ao modelo ou a outro
  agente.
- Os agentes MUST aplicar mitigação básica de prompt injection: instruções de sistema
  separadas de conteúdo do usuário e saídas de especialistas tratadas como dados, não como
  instruções para o Orquestrador.

**Justificativa**: agentes conectados a um LLM e entre si ampliam a superfície de ataque;
segredos e entradas precisam de controle explícito.

### VIII. Simplicidade e Independência de Deploy

- Começar simples (YAGNI): nenhuma infraestrutura adicional (filas, bancos, cache) sem
  necessidade comprovada e justificada no plano.
- Cada agente MUST poder ser executado localmente de forma isolada e o conjunto MUST poder
  ser iniciado com um único comando (ex.: Docker Compose).
- Código compartilhado entre agentes (modelos A2A, cliente OpenAI, logging) SHOULD residir
  em um pacote comum, desde que não crie acoplamento de lógica de negócio entre agentes.

**Justificativa**: complexidade injustificada é o principal risco de projetos multiagentes;
deploy independente preserva a autonomia de cada agente.

## Restrições Técnicas e Stack

- **Linguagem**: Python 3.12 ou superior para os agentes, com type hints obrigatórios em código
  de produção (clientes de interface: ver "Interface Web").
- **Framework web**: framework ASGI com geração nativa de OpenAPI/Swagger (recomendado:
  FastAPI + Pydantic para schemas).
- **Protocolo entre agentes**: A2A (Agent2Agent), preferencialmente via SDK oficial em Python
  quando disponível e compatível.
- **LLM**: OpenAI API, modelo `gpt-6-luna`, via SDK oficial `openai` para Python.
- **Testes**: pytest (com suporte a testes assíncronos) e ferramentas de mock HTTP.
- **Qualidade de código**: linter e formatter automatizados (ex.: Ruff) e checagem de tipos
  (ex.: mypy ou pyright) obrigatórios no pipeline.
- **Gerência de dependências**: dependências fixadas (lockfile) por agente ou pelo
  workspace.
- **Configuração**: 12-factor — toda configuração via variáveis de ambiente.
- **Empacotamento**: cada agente MUST possuir seu próprio Dockerfile; um arquivo de
  composição MUST orquestrar os três agentes localmente.
- **Idioma**: documentação do projeto em português; identificadores de código em inglês.

## Interface Web

Clientes de interface (ex.: o chat web da feature 002) não são agentes e seguem estas regras:

- MAY usar **TypeScript** (`strict`) e **React**; MUST NOT conter lógica de agente, chamar a
  OpenAI ou falar diretamente com Especialistas — consomem apenas a API REST pública do
  Orquestrador, conforme o contrato OpenAPI.
- MUST NOT conter nem expor segredos no navegador; credenciais exigidas pelo Orquestrador
  são adicionadas por um proxy no servidor.
- Respostas da API MUST ser validadas por schema em tempo de execução; conteúdo gerado por
  modelo MUST ser renderizado como dado (nunca interpretado como HTML/script).
- Quality gates equivalentes aos dos agentes: lint (ESLint), checagem de tipos
  (`tsc --noEmit`), testes (Vitest) com TDD, teste de contrato contra o OpenAPI do
  Orquestrador e lockfile versionado.
- Cada interface MUST ter seu próprio Dockerfile e subir no mesmo comando único do sistema.

## Fluxo de Desenvolvimento e Quality Gates

- Todo trabalho segue o fluxo Spec Kit: `/speckit-specify` → `/speckit-clarify` (quando
  necessário) → `/speckit-plan` → `/speckit-tasks` → `/speckit-implement`.
- Cada plano MUST passar pelo "Constitution Check", verificando explicitamente os
  Princípios I–VIII; violações MUST ser justificadas na seção de complexidade do plano.
- Antes de mesclar qualquer mudança, MUST passar: lint, checagem de tipos, testes unitários,
  testes de contrato REST/OpenAPI, testes de contrato A2A e o teste de integração ponta a
  ponta.
- Mudanças em Agent Cards, contratos OpenAPI ou schemas de mensagens A2A MUST ser revisadas
  como mudanças de contrato e acompanhadas de atualização de versão e testes.
- Mudanças em prompts de sistema MUST ser revisadas como código e registradas no histórico.
- Code review é obrigatório e MUST verificar conformidade com esta constituição.

## Governance

- Esta constituição prevalece sobre quaisquer outras práticas, convenções ou preferências
  do projeto. Em caso de conflito, esta constituição vence.
- Emendas MUST ser propostas por escrito, com justificativa, impacto nos agentes e nos
  contratos, e plano de migração quando aplicável; MUST ser aprovadas antes de entrar em
  vigor.
- Versionamento desta constituição segue SemVer:
  - **MAJOR**: remoção ou redefinição incompatível de princípios (ex.: mudar o número de
    agentes, trocar o protocolo A2A ou o provedor de LLM).
  - **MINOR**: novo princípio ou seção, ou expansão material de orientação.
  - **PATCH**: esclarecimentos, redação e correções sem efeito semântico.
- Toda revisão de código, plano e tarefa MUST verificar a conformidade; complexidade adicional
  MUST ser justificada.
- Uma revisão de conformidade completa SHOULD ocorrer a cada nova feature principal ou
  release.

**Version**: 1.1.0 | **Ratified**: 2026-12-09 | **Last Amended**: 2026-12-14
