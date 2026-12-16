/** T010 — validação em runtime das respostas do Orquestrador. */
import { describe, expect, it } from "vitest";

import {
  EspecialistaRegistradoSchema,
  ProblemDetailsSchema,
  RespostaEstruturadaSchema,
} from "../../src/api/schemas";
import { cenarios } from "../mocks/handlers";

describe("RespostaEstruturadaSchema", () => {
  it("aceita uma resposta válida", () => {
    expect(RespostaEstruturadaSchema.parse(cenarios.seguranca()).agentes).toHaveLength(2);
  });

  it("aceita valores de enum desconhecidos (FR-012)", () => {
    const r = RespostaEstruturadaSchema.parse(cenarios.desconhecido());
    expect(r.categoria).toBe("juridico");
    expect(r.agentes[1]?.agente).toBe("legal-agent");
  });

  it("rejeita resposta sem campo obrigatório ou sem agentes", () => {
    const semResposta: Partial<ReturnType<typeof cenarios.suporte>> = cenarios.suporte();
    delete semResposta.resposta;
    expect(RespostaEstruturadaSchema.safeParse(semResposta).success).toBe(false);
    expect(
      RespostaEstruturadaSchema.safeParse({ ...cenarios.suporte(), agentes: [] }).success,
    ).toBe(false);
  });
});

describe("ProblemDetailsSchema", () => {
  const base = { type: "about:blank", title: "Erro", status: 422, detail: "x" };

  it("aceita com e sem errors", () => {
    expect(ProblemDetailsSchema.parse(base).errors).toBeUndefined();
    const comErros = ProblemDetailsSchema.parse({
      ...base,
      correlation_id: "abc",
      errors: [{ campo: "nome", mensagem: "obrigatório" }],
    });
    expect(comErros.errors?.[0]?.campo).toBe("nome");
  });
});

describe("EspecialistaRegistradoSchema", () => {
  it("aceita nome nulo e ultima_verificacao nula", () => {
    const e = EspecialistaRegistradoSchema.parse({
      nome: null,
      base_url: "http://x",
      disponibilidade: "desconhecido",
      ultima_verificacao: null,
    });
    expect(e.skills).toEqual([]);
  });
});
