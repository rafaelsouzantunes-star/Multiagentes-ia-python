# Contrato de UI — comportamento verificável

Comportamentos que os testes de integração (RTL + MSW) e o smoke e2e verificam. Os textos são
contratuais (testes buscam por eles); estilos não são.

## Layout

```text
┌──────────────────────────────────────────────────────────┐
│ Atendimento · Olá, Maria   [Trocar nome] [Nova conversa]  │  ChatHeader
│ Especialistas: ● Segurança disponível ● Comercial ... [⟳] │  SpecialistStatus
├──────────────────────────────────────────────────────────┤
│                         Como redefino minha senha? [você] │  UserMessage
│ [Respondido por: Atendimento (Orquestrador)] [Suporte geral]│ AgentBadges
│ Olá, Maria! Na tela de acesso...                          │  AssistantMessage
│ Próximos passos: • ...                                    │
│ ▸ Detalhes do atendimento                                 │  ResponseDetails
│ ...preparando resposta                                    │  TypingIndicator
├──────────────────────────────────────────────────────────┤
│ [Digite sua pergunta...                  ] 35/2000 [Enviar]│  Composer
└──────────────────────────────────────────────────────────┘
```

## Identificação (NameGate)

- Sem nome: formulário com rótulo **"Como podemos te chamar?"**, campo "Seu nome" e botão
  **"Começar"**. Nome inválido → mensagem "Informe um nome com até 100 caracteres."
- Com nome: cabeçalho mostra **"Olá, {nome}"** e os botões **"Trocar nome"** e **"Nova conversa"**.

## Envio (Composer)

- Campo com rótulo acessível **"Sua pergunta"**; contador `{n}/2000`.
- **Enter** envia; **Shift+Enter** quebra linha. Botão **"Enviar"**.
- Botão desabilitado se vazio/só espaços, acima de 2.000 ou com envio em andamento.
- Durante o envio: **"Preparando resposta…"**; após 10 s acrescenta **"Consultas a especialistas
  podem levar um pouco mais."**

## Mensagem de atendimento (AssistantMessage + AgentBadges)

- Linha **"Respondido por: {rótulos}"** conforme a regra de [data-model.md](../data-model.md#quem-respondeu-fr-007--respondersts).
- Selo de **assunto** com o rótulo da categoria.
- Para cada especialista consultado, um selo **"{rótulo do agente}: {rótulo do estado}"**, com
  ícone/cor por estado: Concluída (verde ✓), Recusada (âmbar ⦸), Falhou/Indisponível/Cancelada
  (vermelho ✕), Respondeu diretamente (azul).
- `status=parcial` → aviso **"Atendimento parcial: parte da sua pergunta pode não ter sido
  respondida."**; `status=falha` → aviso **"Atendimento não concluído."**
- Próximos passos sob o título **"Próximos passos"**, em lista.
- **"Detalhes do atendimento"** (`<details>`): por agente, rótulo, estado, habilidade e
  `duracao_ms` formatado em segundos; `atendimento_id`, `correlation_id`, horário local.
- Texto renderizado como Markdown seguro: HTML aparece como texto literal; nenhum `<script>`,
  `<img onerror>` ou `javascript:` é executado.

## Mensagens de erro (ErrorMessage)

| Falha | Texto | Ação |
|-------|-------|------|
| `validacao` | "Não foi possível enviar: verifique {nome/a pergunta}." | — |
| `nao_autorizado` | "Acesso ao atendimento não autorizado. Avise o administrador." | Tentar novamente |
| `limite` | "Muitas perguntas em sequência. Aguarde alguns segundos e tente de novo." | Tentar novamente |
| `indisponivel` | "O atendimento está temporariamente indisponível. Tente novamente em instantes." | Tentar novamente |
| `erro_interno` | "Ocorreu um erro inesperado no atendimento." | Tentar novamente |
| `tempo_esgotado` | "O atendimento demorou mais que o esperado." | Tentar novamente |
| `rede` | "Sem conexão com o atendimento. Verifique sua internet." | Tentar novamente |
| `resposta_invalida` | "Recebemos uma resposta inesperada do atendimento." | Tentar novamente |
| `interrompida` | "O envio foi interrompido." | Tentar novamente |

"Tentar novamente" reenvia o mesmo texto (nova mensagem de usuário não é duplicada; a mensagem de
erro é substituída pelo novo envio).

## Disponibilidade (SpecialistStatus)

- Um item por especialista: **"{rótulo}: disponível | indisponível | desconhecido"**.
- Botão **"Atualizar disponibilidade"**. Falha na consulta → todos "desconhecido"; o chat segue.

## Acessibilidade

- Lista de mensagens com `role="log"` e `aria-live="polite"` (respostas anunciadas).
- Todos os controles alcançáveis por Tab, com foco visível; foco volta ao campo de pergunta após
  cada resposta.
- Estados nunca comunicados só por cor (texto sempre presente).
- Verificação automatizada (vitest-axe) sem violações `serious`/`critical`.
