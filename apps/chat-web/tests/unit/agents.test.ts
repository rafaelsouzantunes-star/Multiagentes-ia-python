/** T012 — rótulos amigáveis de agentes, estados, categorias e status. */
import { describe, expect, it } from "vitest";

import { avisoStatus, rotuloAgente, rotuloCategoria, rotuloEstado } from "../../src/domain/agents";

describe("rótulos", () => {
  it("agentes conhecidos e desconhecidos", () => {
    expect(rotuloAgente("orquestrador")).toBe("Atendimento (Orquestrador)");
    expect(rotuloAgente("security-agent")).toBe("Especialista em Segurança da Informação");
    expect(rotuloAgente("commercial-agent")).toBe("Especialista Comercial");
    expect(rotuloAgente("legal-agent")).toBe("legal-agent");
  });

  it("estados com texto e tom", () => {
    expect(rotuloEstado("DIRETO")).toEqual({ texto: "Respondeu diretamente", tom: "info" });
    expect(rotuloEstado("COMPLETED")).toEqual({ texto: "Concluída", tom: "sucesso" });
    expect(rotuloEstado("REJECTED")).toEqual({ texto: "Recusada", tom: "alerta" });
    for (const e of ["FAILED", "INDISPONIVEL", "CANCELED"]) {
      expect(rotuloEstado(e).tom).toBe("erro");
    }
    expect(rotuloEstado("INDISPONIVEL").texto).toBe("Indisponível");
    expect(rotuloEstado("WORKING").texto).toBe("Pendente");
    expect(rotuloEstado("NOVO_ESTADO")).toEqual({ texto: "NOVO_ESTADO", tom: "info" });
  });

  it("categorias", () => {
    expect(rotuloCategoria("suporte_geral")).toBe("Suporte geral");
    expect(rotuloCategoria("seguranca_informacao")).toBe("Segurança da informação");
    expect(rotuloCategoria("comercial")).toBe("Comercial");
    expect(rotuloCategoria("multipla")).toBe("Múltiplos assuntos");
    expect(rotuloCategoria("fora_de_escopo")).toBe("Fora de escopo");
    expect(rotuloCategoria("juridico")).toBe("juridico");
  });

  it("avisos de status", () => {
    expect(avisoStatus("concluido")).toBeNull();
    expect(avisoStatus("parcial")).toBe(
      "Atendimento parcial: parte da sua pergunta pode não ter sido respondida.",
    );
    expect(avisoStatus("falha")).toBe("Atendimento não concluído.");
    expect(avisoStatus("outro")).toBeNull();
  });
});
