/** T011 — cliente HTTP do Orquestrador: requisição, validação e mapeamento de falhas. */
import { HttpResponse, http } from "msw";
import { afterEach, describe, expect, it, vi } from "vitest";

import {
  FalhaAtendimento,
  enviarPergunta,
  listarEspecialistas,
} from "../../src/api/orchestratorClient";
import { ATENDIMENTOS, ESPECIALISTAS, atendimento, cenarios, problema } from "../mocks/handlers";
import { server } from "../mocks/server";

const CID = "3f6c0d1e-6a0b-4c1f-9e7a-1b2c3d4e5f60";

async function falhaDe(promessa: Promise<unknown>): Promise<FalhaAtendimento> {
  try {
    await promessa;
  } catch (erro) {
    expect(erro).toBeInstanceOf(FalhaAtendimento);
    return erro as FalhaAtendimento;
  }
  throw new Error("era esperada uma falha");
}

afterEach(() => vi.useRealTimers());

describe("enviarPergunta", () => {
  it("envia nome, pergunta e X-Correlation-ID para /api/v1/atendimentos", async () => {
    let recebido: { corpo: unknown; cid: string | null; url: string } | undefined;
    server.use(
      http.post(ATENDIMENTOS, async ({ request }) => {
        recebido = {
          corpo: await request.json(),
          cid: request.headers.get("X-Correlation-ID"),
          url: new URL(request.url).pathname,
        };
        return HttpResponse.json(cenarios.suporte());
      }),
    );
    const r = await enviarPergunta({ nome: "Maria", pergunta: "Oi?", correlationId: CID });
    expect(recebido).toEqual({
      corpo: { nome: "Maria", pergunta: "Oi?" },
      cid: CID,
      url: "/api/v1/atendimentos",
    });
    expect(r.categoria).toBe("suporte_geral");
  });

  it("devolve a resposta validada", async () => {
    server.use(atendimento(() => cenarios.multipla()));
    const r = await enviarPergunta({ nome: "Ana", pergunta: "ISO?", correlationId: CID });
    expect(r.agentes.map((a) => a.agente)).toEqual([
      "orquestrador",
      "security-agent",
      "commercial-agent",
    ]);
    expect(r.correlation_id).toBe(CID);
  });

  it.each([
    [401, "nao_autorizado"],
    [403, "nao_autorizado"],
    [429, "limite"],
    [500, "erro_interno"],
    [400, "erro_interno"],
    [502, "indisponivel"],
    [503, "indisponivel"],
    [504, "indisponivel"],
  ] as const)("HTTP %i vira falha %s com o correlation_id do problema", async (status, tipo) => {
    server.use(problema(status));
    const falha = await falhaDe(enviarPergunta({ nome: "M", pergunta: "x", correlationId: CID }));
    expect(falha.tipo).toBe(tipo);
    expect(falha.correlationId).toBe("11111111-2222-4333-8444-555555555555");
  });

  it("422 vira falha de validação com os campos", async () => {
    server.use(problema(422, { errors: [{ campo: "pergunta", mensagem: "muito longa" }] }));
    const falha = await falhaDe(enviarPergunta({ nome: "M", pergunta: "x", correlationId: CID }));
    expect(falha.tipo).toBe("validacao");
    expect(falha.campos).toEqual(["pergunta"]);
  });

  it("erro do proxy sem ProblemDetails ainda é mapeado", async () => {
    server.use(http.post(ATENDIMENTOS, () => new HttpResponse("Bad Gateway", { status: 502 })));
    const falha = await falhaDe(enviarPergunta({ nome: "M", pergunta: "x", correlationId: CID }));
    expect(falha.tipo).toBe("indisponivel");
    expect(falha.correlationId).toBeNull();
  });

  it("corpo 200 fora do schema vira resposta_invalida", async () => {
    server.use(http.post(ATENDIMENTOS, () => HttpResponse.json({ ok: true })));
    const falha = await falhaDe(enviarPergunta({ nome: "M", pergunta: "x", correlationId: CID }));
    expect(falha.tipo).toBe("resposta_invalida");
  });

  it("falha de rede vira rede", async () => {
    server.use(http.post(ATENDIMENTOS, () => HttpResponse.error()));
    const falha = await falhaDe(enviarPergunta({ nome: "M", pergunta: "x", correlationId: CID }));
    expect(falha.tipo).toBe("rede");
  });

  it("sem resposta no tempo limite vira tempo_esgotado", async () => {
    server.use(atendimento(undefined, { atrasoMs: 5_000 }));
    const falha = await falhaDe(
      enviarPergunta({ nome: "M", pergunta: "x", correlationId: CID, tempoLimiteMs: 50 }),
    );
    expect(falha.tipo).toBe("tempo_esgotado");
  });
});

describe("listarEspecialistas", () => {
  it("devolve a lista validada", async () => {
    const lista = await listarEspecialistas();
    expect(lista.map((e) => e.nome)).toEqual(["security-agent", "commercial-agent"]);
  });

  it("falha em erro HTTP ou corpo inválido", async () => {
    server.use(http.get(ESPECIALISTAS, () => new HttpResponse(null, { status: 500 })));
    await expect(listarEspecialistas()).rejects.toBeInstanceOf(FalhaAtendimento);
    server.use(http.get(ESPECIALISTAS, () => HttpResponse.json({ nao: "lista" })));
    await expect(listarEspecialistas()).rejects.toBeInstanceOf(FalhaAtendimento);
  });
});
