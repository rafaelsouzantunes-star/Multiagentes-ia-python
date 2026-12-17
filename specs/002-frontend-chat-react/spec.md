# Feature Specification: Frontend de Chat para o Atendimento Multiagente

**Feature Branch**: `002-frontend-chat-react`

**Created**: 2026-12-14

**Status**: Draft

**Input**: User description: "Crie uma especificação nova (002) para desenvolvimento frontend do sistema multiagentes. Deverá ser criado um projeto REACT com usabilidade parecida com um chat que permita fazer chamadas para o agente orquestrador. O frontend deverá integrar-se a API do agente orquestrador e exibir as respostas. Na exibição da resposta deverá mostrar o retorno obtido bem como qual agente respondeu a pergunta. Não implemente código nesta etapa."

## Visão Geral

O atendimento multiagente da feature 001 hoje só é acessível por API (Swagger ou `curl`). Esta
feature entrega uma **interface web de chat** para que clientes e equipes de atendimento conversem
com o **Agente Orquestrador** como em um aplicativo de mensagens: o usuário se identifica pelo
nome, digita perguntas, e cada resposta aparece na conversa junto com a **identificação de quais
agentes a produziram** (Orquestrador, Especialista em Segurança da Informação, Especialista
Comercial), os próximos passos sugeridos e o resultado do atendimento.

A interface é um cliente do Orquestrador: não fala diretamente com os especialistas nem com o
modelo de IA, e não altera as regras de atendimento definidas na feature 001.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Conversar com o atendimento em formato de chat (Priority: P1)

Uma pessoa abre a aplicação, informa seu nome uma vez e passa a enviar perguntas em uma caixa de
mensagem. Cada pergunta aparece imediatamente na conversa como mensagem do usuário; enquanto o
atendimento é processado, a conversa mostra que a resposta está sendo preparada; ao concluir, a
resposta aparece como mensagem do atendimento, logo abaixo da pergunta, e a pessoa pode
continuar perguntando.

**Why this priority**: é o núcleo da feature — sem ele não há interface utilizável. Sozinha, já
substitui o uso da API por uma experiência de chat para qualquer pergunta.

**Independent Test**: com o Orquestrador em execução, abrir a aplicação, informar o nome
"Maria", enviar "Como redefino minha senha do portal?" e verificar que a pergunta e a resposta
(que cita "Maria") aparecem em sequência na conversa.

**Acceptance Scenarios**:

1. **Given** a aplicação aberta pela primeira vez, **When** a pessoa ainda não informou o nome,
   **Then** a aplicação solicita o nome antes de permitir o envio de perguntas.
2. **Given** o nome informado, **When** a pessoa digita uma pergunta e envia (botão ou tecla
   Enter), **Then** a pergunta aparece na conversa imediatamente, a caixa de mensagem é limpa e um
   indicador de "preparando resposta" é exibido.
3. **Given** um atendimento em andamento, **When** a resposta chega, **Then** o indicador some e
   a resposta é exibida como mensagem do atendimento, preservando parágrafos e listas do texto.
4. **Given** um atendimento em andamento, **When** a pessoa tenta enviar outra pergunta, **Then**
   o envio fica bloqueado até a resposta atual chegar (uma pergunta por vez).
5. **Given** a caixa de mensagem vazia ou só com espaços, **When** a pessoa tenta enviar, **Then**
   nada é enviado.
6. **Given** várias trocas na conversa, **When** uma nova mensagem é adicionada, **Then** a
   conversa rola automaticamente para a mensagem mais recente.

---

### User Story 2 - Saber quais agentes responderam (Priority: P1)

Em cada resposta, a pessoa vê claramente **qual agente respondeu**: quando o próprio Orquestrador
responde, a mensagem é identificada como do "Atendimento (Orquestrador)"; quando houve consulta a
especialistas, a mensagem indica cada especialista envolvido (ex.: "Especialista em Segurança da
Informação", "Especialista Comercial") e se a consulta a ele foi bem-sucedida. A resposta também
mostra o assunto identificado (suporte geral, segurança, comercial, múltiplos assuntos ou fora de
escopo).

**Why this priority**: é um requisito explícito do pedido e o diferencial da interface:
transparência sobre a colaboração entre agentes.

**Independent Test**: enviar "Os dados dos meus clientes são criptografados?" e verificar que a
resposta identifica o Especialista em Segurança da Informação como agente que respondeu, com
consulta concluída, e o assunto "Segurança da informação".

**Acceptance Scenarios**:

1. **Given** uma pergunta de suporte geral, **When** a resposta é exibida, **Then** ela é
   identificada como respondida pelo Orquestrador, sem especialistas.
2. **Given** uma pergunta de segurança, **When** a resposta é exibida, **Then** o Especialista em
   Segurança da Informação aparece como agente responsável, com indicação de consulta concluída.
3. **Given** uma pergunta comercial, **When** a resposta é exibida, **Then** o Especialista
   Comercial aparece como agente responsável.
4. **Given** uma pergunta que envolve segurança e comercial, **When** a resposta é exibida,
   **Then** os dois especialistas aparecem como participantes e o assunto é "Múltiplos assuntos".
5. **Given** qualquer resposta, **When** a pessoa quer mais detalhes, **Then** pode ver, para cada
   agente envolvido, o resultado da consulta (concluída, recusada, falhou, indisponível, cancelada)
   e o tempo que levou, além do identificador do atendimento para suporte.

---

### User Story 3 - Entender falhas e tentar de novo (Priority: P2)

Quando algo dá errado — um especialista está fora do ar, o serviço de IA está indisponível, a
pergunta é inválida, o Orquestrador não responde ou a conexão cai — a pessoa vê uma mensagem
clara na própria conversa, sem jargão técnico, e pode reenviar a pergunta sem redigitá-la.
Respostas em que apenas parte do atendimento foi concluída são sinalizadas como parciais.

**Why this priority**: a feature 001 devolve resultados parciais e falhas de forma estruturada;
sem tratá-los a interface ficaria enganosa ou travada.

**Independent Test**: com o Especialista em Segurança parado, enviar uma pergunta de segurança e
verificar que a resposta é exibida com o aviso de atendimento não concluído e a indicação do
especialista indisponível; com o Orquestrador parado, enviar qualquer pergunta e verificar a
mensagem de erro com opção de tentar novamente.

**Acceptance Scenarios**:

1. **Given** uma resposta com resultado "parcial", **When** ela é exibida, **Then** há um aviso
   visível de que parte da pergunta pode não ter sido respondida.
2. **Given** uma resposta com resultado "falha", **When** ela é exibida, **Then** há um aviso de
   que o atendimento não pôde ser concluído, junto com a mensagem e os próximos passos recebidos.
3. **Given** o Orquestrador inacessível ou sem resposta dentro do tempo limite, **When** a pessoa
   envia uma pergunta, **Then** a conversa mostra uma mensagem de erro amigável e um botão para
   tentar novamente a mesma pergunta.
4. **Given** o serviço de IA indisponível (o Orquestrador informa indisponibilidade temporária),
   **When** a resposta chega, **Then** a mensagem orienta a tentar novamente em instantes.
5. **Given** uma pergunta rejeitada por validação (ex.: longa demais), **When** a resposta chega,
   **Then** a mensagem explica o problema em linguagem simples, indicando o campo afetado.

---

### User Story 4 - Próximos passos e gestão da conversa (Priority: P3)

Cada resposta mostra os **próximos passos** sugeridos em forma de lista. A pessoa pode começar uma
nova conversa (limpar o histórico) e trocar o nome informado. A conversa permanece visível se a
página for recarregada na mesma sessão do navegador.

**Why this priority**: melhora a utilidade e o conforto, mas o chat funciona sem isso.

**Independent Test**: enviar uma pergunta comercial, verificar a lista de próximos passos,
recarregar a página e confirmar que a conversa continua; usar "Nova conversa" e verificar que o
histórico é limpo.

**Acceptance Scenarios**:

1. **Given** uma resposta com próximos passos, **When** ela é exibida, **Then** os passos aparecem
   como lista separada do texto principal.
2. **Given** uma conversa em andamento, **When** a pessoa recarrega a página na mesma aba,
   **Then** as mensagens anteriores e o nome continuam visíveis.
3. **Given** uma conversa com mensagens, **When** a pessoa escolhe "Nova conversa" e confirma,
   **Then** o histórico é apagado e o nome é mantido.
4. **Given** a pessoa quer usar outro nome, **When** escolhe trocar o nome, **Then** as próximas
   perguntas são enviadas com o novo nome.

---

### User Story 5 - Ver a disponibilidade dos agentes (Priority: P3)

A interface mostra, de forma discreta, quais especialistas estão disponíveis no momento, para que
a pessoa (ou a equipe de atendimento) saiba de antemão se perguntas de segurança ou comerciais
poderão ser respondidas por completo.

**Why this priority**: informativo; útil para operação, mas não necessário para conversar.

**Independent Test**: com os três agentes no ar, verificar os dois especialistas como
disponíveis; parar um especialista e, após a atualização, vê-lo como indisponível.

**Acceptance Scenarios**:

1. **Given** os especialistas no ar, **When** a aplicação é aberta, **Then** ambos aparecem como
   disponíveis.
2. **Given** um especialista fora do ar, **When** a informação é atualizada (automaticamente a
   cada minuto ou por ação da pessoa), **Then** ele aparece como indisponível.
3. **Given** que não foi possível obter a disponibilidade, **When** a aplicação é aberta, **Then**
   o chat continua funcionando normalmente e a disponibilidade aparece como desconhecida.

---

### Edge Cases

- Resposta muito longa (até 8.000 caracteres): exibida por completo, com quebra de linha, sem
  quebrar o layout.
- Pergunta no limite de 2.000 caracteres: a interface mostra o contador e impede ultrapassar o
  limite antes do envio; nome limitado a 100 caracteres.
- Quebras de linha na pergunta: Shift+Enter insere nova linha; Enter envia.
- Conteúdo da resposta com marcação ou código HTML: exibido como texto seguro, nunca executado.
- Respostas fora de ordem ou duplicadas: cada resposta é associada à pergunta que a originou.
- Orquestrador exige chave de acesso: a interface informa que o acesso não foi autorizado.
- Atendimento demora (até ~30 s em casos de especialista lento): o indicador continua visível e,
  após 10 s, informa que a consulta a especialistas pode levar mais tempo.
- Telas pequenas (celular): a conversa e a caixa de mensagem continuam utilizáveis sem rolagem
  horizontal.
- Navegação por teclado e leitores de tela: novas respostas são anunciadas; todos os controles
  são acessíveis por teclado.

## Requirements *(mandatory)*

### Functional Requirements

**Identificação e envio**

- **FR-001**: A aplicação MUST solicitar o nome da pessoa (1–100 caracteres, não vazio) antes do
  primeiro envio e reutilizá-lo em todas as perguntas da sessão.
- **FR-002**: A aplicação MUST permitir digitar perguntas de 1 a 2.000 caracteres, exibindo um
  contador de caracteres e impedindo envio vazio, só com espaços ou acima do limite.
- **FR-003**: A aplicação MUST enviar cada pergunta, com o nome, ao Agente Orquestrador e exibir a
  pergunta na conversa imediatamente após o envio.
- **FR-004**: A aplicação MUST permitir apenas um atendimento em andamento por vez, bloqueando
  novos envios até a resposta ou erro.
- **FR-005**: A aplicação MUST enviar um identificador de correlação único por pergunta e exibi-lo
  (junto do identificador do atendimento) nos detalhes da resposta, para rastreio pelo suporte.

**Exibição da resposta**

- **FR-006**: A aplicação MUST exibir a resposta do Orquestrador como mensagem do atendimento,
  preservando parágrafos, listas e ênfases simples do texto, sem interpretar HTML recebido.
- **FR-007**: Cada resposta MUST identificar **qual agente respondeu**: o Orquestrador quando não
  houve especialistas; caso contrário, cada especialista consultado, com nome amigável
  ("Especialista em Segurança da Informação", "Especialista Comercial").
- **FR-008**: Cada resposta MUST mostrar, para cada agente envolvido, o resultado da sua
  participação (direto, concluída, recusada, falhou, indisponível, cancelada) com rótulo e cor
  distintos e texto equivalente (não depender só de cor).
- **FR-009**: Cada resposta MUST exibir o assunto identificado (suporte geral, segurança da
  informação, comercial, múltiplos assuntos, fora de escopo).
- **FR-010**: Cada resposta MUST exibir os próximos passos (quando houver) como lista separada.
- **FR-011**: A aplicação MUST exibir, sob demanda, os detalhes técnicos da resposta: tempo de
  cada agente, identificador do atendimento, identificador de correlação e horário da resposta.
- **FR-012**: Agentes desconhecidos (nomes novos que venham a existir) MUST ser exibidos com o
  nome recebido, sem erro.

**Falhas**

- **FR-013**: Respostas com resultado "parcial" ou "falha" MUST ser sinalizadas com aviso visível
  e texto explicativo, mantendo o conteúdo recebido.
- **FR-014**: Erros de comunicação (rede, tempo limite de 60 s, indisponibilidade, erro interno,
  não autorizado, limite de requisições) MUST gerar mensagem amigável na conversa, sem detalhes
  técnicos, com ação "Tentar novamente" que reenvia a mesma pergunta.
- **FR-015**: Erros de validação devolvidos pelo Orquestrador MUST ser exibidos em linguagem
  simples, indicando o campo afetado (nome ou pergunta).
- **FR-016**: A aplicação MUST permanecer utilizável após qualquer erro (sem recarregar a página).

**Conversa e sessão**

- **FR-017**: A conversa MUST rolar automaticamente para a mensagem mais recente.
- **FR-018**: A aplicação MUST manter a conversa e o nome durante a sessão do navegador
  (sobrevivendo a recarregamento da aba) e MUST NOT armazená-los além da sessão.
- **FR-019**: A aplicação MUST oferecer "Nova conversa" (com confirmação) e "Trocar nome".
- **FR-020**: A aplicação MUST indicar atendimento em andamento e, após 10 s, informar que
  consultas a especialistas podem demorar mais.

**Disponibilidade**

- **FR-021**: A aplicação MUST exibir a disponibilidade de cada especialista informada pelo
  Orquestrador, atualizada a cada 60 s e sob demanda; falha nessa consulta MUST NOT afetar o chat.

**Qualidade e operação**

- **FR-022**: A interface MUST ser responsiva (a partir de 360 px de largura) e acessível por
  teclado, com anúncio de novas mensagens a leitores de tela e contraste adequado (WCAG 2.1 AA).
- **FR-023**: O endereço do Orquestrador MUST ser configurável sem alterar o código, e a aplicação
  MUST poder ser executada localmente e junto com os demais agentes pelo mesmo comando único de
  inicialização do sistema.
- **FR-024**: A aplicação MUST NOT conter nem expor segredos (chaves de API); se o acesso ao
  Orquestrador exigir chave, ela MUST ser adicionada fora do navegador.
- **FR-025**: Textos da interface MUST estar em português do Brasil.

### Key Entities *(include if feature involves data)*

- **Sessão do usuário**: nome informado e conversa atual; existe apenas no navegador durante a
  sessão.
- **Mensagem do usuário**: texto da pergunta, horário de envio, identificador de correlação e
  estado do envio (enviando, respondida, erro).
- **Mensagem do atendimento**: resposta recebida do Orquestrador — texto, assunto, resultado
  (concluído, parcial, falha), lista de agentes participantes, próximos passos, identificador do
  atendimento e horário; ou um erro amigável associado à pergunta original.
- **Agente participante**: nome técnico, nome amigável, resultado da participação, habilidade
  usada (quando houver) e duração.
- **Disponibilidade de especialista**: nome, situação (disponível, indisponível, desconhecida),
  habilidades e horário da última verificação.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Uma pessoa que nunca usou a aplicação consegue informar o nome e receber a primeira
  resposta em menos de 1 minuto, sem instruções.
- **SC-002**: Em 100% das respostas exibidas, o agente (ou agentes) que respondeu está
  identificado corretamente, conforme o retorno do Orquestrador.
- **SC-003**: A pergunta aparece na conversa em menos de 100 ms após o envio, e a resposta é
  exibida em até 1 s depois de chegar do Orquestrador.
- **SC-004**: Em 100% dos cenários de falha (Orquestrador fora do ar, especialista fora do ar,
  serviço de IA indisponível, validação, tempo esgotado), a pessoa vê uma mensagem compreensível
  e consegue tentar novamente sem recarregar a página.
- **SC-005**: A aplicação abre e fica pronta para uso em menos de 2 s em uma conexão de banda
  larga comum.
- **SC-006**: A interface é utilizável em telas de 360 px a 1920 px de largura e passa em uma
  verificação automatizada de acessibilidade sem violações graves.
- **SC-007**: Nenhum conteúdo recebido nas respostas é executado como código na página (0
  ocorrências em teste com respostas contendo HTML e scripts).
- **SC-008**: O sistema completo (três agentes + interface) sobe com o mesmo comando único da
  feature 001 e a interface fica acessível por um endereço local.

## Assumptions

- **Público**: clientes e equipes de atendimento da empresa, em navegadores modernos (duas
  últimas versões de Chrome, Edge, Firefox e Safari). Sem suporte a navegadores legados.
- **Tecnologia**: o pedido define que a interface será um projeto **React**. A constituição do
  projeto trata dos agentes em Python; a inclusão de um componente de interface em outra stack
  será justificada no plano (Constitution Check) e, se necessário, a constituição será emendada.
- **Integração**: a interface usa somente a API pública do Orquestrador da feature 001 (envio de
  atendimento e lista de especialistas). Não há chamadas diretas aos especialistas nem ao modelo.
- **Acesso pelo navegador**: o Orquestrador precisará aceitar chamadas vindas da interface (ou a
  interface será servida por um intermediário no mesmo endereço). Ajustes mínimos de
  configuração no Orquestrador são parte desta feature, sem mudar o contrato da API.
- **Autenticação**: sem login de usuário na v1. O nome é apenas informativo. Se o Orquestrador for
  configurado com chave de acesso, a chave é injetada por um intermediário no servidor, nunca no
  navegador.
- **Conversa sem contexto**: cada pergunta é um atendimento independente (a feature 001 não
  mantém contexto entre perguntas); o histórico é apenas visual.
- **Persistência**: nenhuma persistência no servidor; o histórico vive apenas na sessão do
  navegador e é descartado ao fechar a aba.
- **Respostas em tempo real**: a resposta chega completa (sem digitação progressiva), pois o
  Orquestrador responde de uma vez.
- **Idioma**: apenas português do Brasil na v1.
- **Fora de escopo**: login/contas, histórico entre dispositivos, anexos, voz, avaliação de
  respostas, painel administrativo e edição do catálogo comercial.
