/** T013 — reducer da conversa, validações e persistência na sessão (data-model.md). */
import { describe, expect, it } from "vitest";

import {
  CHAVE_SESSAO,
  LIMITE_MENSAGENS,
  type ChatState,
  carregarEstado,
  chatReducer,
  estadoInicial,
  salvarEstado,
  validarNome,
  validarPergunta,
} from "../../src/domain/chatReducer";
import { cenarios } from "../mocks/handlers";

const AGORA = "2026-12-14T14:00:00.000Z";

function comNome(nome = "Maria"): ChatState {
  return chatReducer(estadoInicial(), { tipo: "definirNome", nome });
}

function enviar(state: ChatState, id = "p1", texto = "Oi?"): ChatState {
  return chatReducer(state, { tipo: "enviar", id, texto, correlationId: `c-${id}`, agora: AGORA });
}

describe("validações", () => {
  it("nome: 1–100 caracteres após trim, sem caracteres de controle", () => {
    expect(validarNome("  Maria ")).toBeNull();
    expect(validarNome("   ")).not.toBeNull();
    expect(validarNome("a".repeat(100))).toBeNull();
    expect(validarNome("a".repeat(101))).not.toBeNull();
    expect(validarNome("Ma\u0000ria")).not.toBeNull();
  });

  it("pergunta: 1–2000 caracteres, quebras de linha permitidas", () => {
    expect(validarPergunta("Linha 1\nLinha 2\tok")).toBeNull();
    expect(validarPergunta(" \n ")).not.toBeNull();
    expect(validarPergunta("p".repeat(2000))).toBeNull();
    expect(validarPergunta("p".repeat(2001))).not.toBeNull();
    expect(validarPergunta("Oi\u0007")).not.toBeNull();
  });
});

describe("transições", () => {
  it("SemNome → Pronto com nome normalizado; nome inválido é ignorado", () => {
    expect(comNome("  Maria  ").nome).toBe("Maria");
    expect(chatReducer(estadoInicial(), { tipo: "definirNome", nome: " " }).nome).toBeNull();
  });

  it("enviar adiciona mensagem do usuário e marca pendente", () => {
    const s = enviar(comNome(), "p1", "  Como redefino a senha?  ");
    expect(s.pendente).toBe("p1");
    expect(s.mensagens).toEqual([
      {
        tipo: "usuario",
        id: "p1",
        texto: "Como redefino a senha?",
        correlationId: "c-p1",
        enviadaEm: AGORA,
        estado: "enviando",
      },
    ]);
  });

  it("não envia sem nome, com pergunta inválida ou com outro envio pendente", () => {
    expect(enviar(estadoInicial()).mensagens).toHaveLength(0);
    expect(enviar(comNome(), "p1", "   ").mensagens).toHaveLength(0);
    const pendente = enviar(comNome(), "p1");
    expect(enviar(pendente, "p2").mensagens).toHaveLength(1);
  });

  it("receberResposta conclui o envio pendente", () => {
    const s = chatReducer(enviar(comNome()), {
      tipo: "receberResposta",
      id: "r1",
      perguntaId: "p1",
      resposta: cenarios.suporte(),
      agora: AGORA,
    });
    expect(s.pendente).toBeNull();
    expect(s.mensagens[0]).toMatchObject({ estado: "respondida" });
    expect(s.mensagens[1]).toMatchObject({ tipo: "atendimento", perguntaId: "p1" });
  });

  it("respostas de outra pergunta são ignoradas", () => {
    const antes = enviar(comNome());
    const depois = chatReducer(antes, {
      tipo: "receberResposta",
      id: "r1",
      perguntaId: "outra",
      resposta: cenarios.suporte(),
      agora: AGORA,
    });
    expect(depois).toBe(antes);
  });

  it("receberErro marca erro e tentarNovamente reenvia sem duplicar a pergunta", () => {
    let s = chatReducer(enviar(comNome()), {
      tipo: "receberErro",
      id: "e1",
      perguntaId: "p1",
      falha: "indisponivel",
      campos: [],
      correlationId: null,
    });
    expect(s.pendente).toBeNull();
    expect(s.mensagens.map((m) => m.tipo)).toEqual(["usuario", "erro"]);
    expect(s.mensagens[0]).toMatchObject({ estado: "erro" });

    s = chatReducer(s, { tipo: "tentarNovamente", perguntaId: "p1", correlationId: "c-novo" });
    expect(s.pendente).toBe("p1");
    expect(s.mensagens).toHaveLength(1);
    expect(s.mensagens[0]).toMatchObject({ estado: "enviando", correlationId: "c-novo" });
  });

  it("nova conversa limpa mensagens e mantém o nome; trocar nome volta para SemNome", () => {
    const s = enviar(comNome());
    const limpo = chatReducer(s, { tipo: "novaConversa" });
    expect(limpo.mensagens).toEqual([]);
    expect(limpo.pendente).toBeNull();
    expect(limpo.nome).toBe("Maria");
    expect(chatReducer(s, { tipo: "trocarNome" }).nome).toBeNull();
  });

  it(`mantém no máximo ${LIMITE_MENSAGENS} mensagens`, () => {
    let s = comNome();
    for (let i = 0; i < LIMITE_MENSAGENS; i++) {
      s = enviar(s, `p${i}`);
      s = chatReducer(s, {
        tipo: "receberResposta",
        id: `r${i}`,
        perguntaId: `p${i}`,
        resposta: cenarios.suporte(),
        agora: AGORA,
      });
    }
    expect(s.mensagens).toHaveLength(LIMITE_MENSAGENS);
    expect(s.mensagens.at(-1)).toMatchObject({ id: `r${LIMITE_MENSAGENS - 1}` });
  });
});

describe("persistência na sessão", () => {
  it("salva e restaura nome e conversa", () => {
    const s = chatReducer(enviar(comNome()), {
      tipo: "receberResposta",
      id: "r1",
      perguntaId: "p1",
      resposta: cenarios.suporte(),
      agora: AGORA,
    });
    salvarEstado(s);
    expect(carregarEstado()).toEqual(s);
  });

  it("envio interrompido pelo recarregamento vira erro 'interrompida'", () => {
    salvarEstado(enviar(comNome()));
    const s = carregarEstado();
    expect(s.pendente).toBeNull();
    expect(s.mensagens[0]).toMatchObject({ estado: "erro" });
    expect(s.mensagens[1]).toMatchObject({ tipo: "erro", falha: "interrompida", perguntaId: "p1" });
  });

  it("versão diferente ou JSON inválido descartam o estado", () => {
    sessionStorage.setItem(CHAVE_SESSAO, JSON.stringify({ ...comNome(), versao: 99 }));
    expect(carregarEstado()).toEqual(estadoInicial());
    sessionStorage.setItem(CHAVE_SESSAO, "{quebrado");
    expect(carregarEstado()).toEqual(estadoInicial());
  });
});
