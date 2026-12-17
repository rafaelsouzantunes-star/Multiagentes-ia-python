/** T012 — regra "quem respondeu" (data-model.md, seção "Quem respondeu"). */
import { describe, expect, it } from "vitest";

import { quemRespondeu } from "../../src/domain/responder";
import { cenarios } from "../mocks/handlers";

describe("quemRespondeu", () => {
  it("suporte geral: Orquestrador, sem consultados", () => {
    const r = quemRespondeu(cenarios.suporte());
    expect(r.respondentes).toEqual(["orquestrador"]);
    expect(r.consultados).toEqual([]);
  });

  it("especialista COMPLETED responde", () => {
    expect(quemRespondeu(cenarios.seguranca()).respondentes).toEqual(["security-agent"]);
    expect(quemRespondeu(cenarios.comercial()).respondentes).toEqual(["commercial-agent"]);
  });

  it("múltiplos: os dois especialistas", () => {
    const r = quemRespondeu(cenarios.multipla());
    expect(r.respondentes).toEqual(["security-agent", "commercial-agent"]);
    expect(r.consultados.map((a) => a.agente)).toEqual(["security-agent", "commercial-agent"]);
  });

  it("recusa de pedido indevido: o especialista que recusou", () => {
    expect(quemRespondeu(cenarios.recusa()).respondentes).toEqual(["security-agent"]);
  });

  it("especialista fora do domínio: o Orquestrador respondeu", () => {
    const r = quemRespondeu(cenarios.foraDominio());
    expect(r.respondentes).toEqual(["orquestrador"]);
    expect(r.consultados[0]?.estado).toBe("REJECTED");
  });

  it("falha do especialista: o Orquestrador respondeu", () => {
    expect(quemRespondeu(cenarios.falha()).respondentes).toEqual(["orquestrador"]);
  });

  it("parcial: apenas quem concluiu", () => {
    const r = quemRespondeu(cenarios.parcial());
    expect(r.respondentes).toEqual(["security-agent"]);
    expect(r.consultados).toHaveLength(2);
  });

  it("agente desconhecido concluído também conta", () => {
    expect(quemRespondeu(cenarios.desconhecido()).respondentes).toEqual(["legal-agent"]);
  });
});
