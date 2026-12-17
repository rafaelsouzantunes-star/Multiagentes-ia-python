/** T030 — US2: cada resposta mostra quais agentes responderam. */
import { screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { RespostaEstruturada } from "../../src/api/schemas";
import { atendimento, cenarios } from "../mocks/handlers";
import { server } from "../mocks/server";
import { informarNome, perguntar, renderApp, ultimaResposta } from "./helpers";

async function responderCom(resposta: () => RespostaEstruturada): Promise<HTMLElement> {
  server.use(atendimento(resposta));
  const { user } = renderApp();
  await informarNome(user);
  await perguntar(user, "pergunta");
  return ultimaResposta();
}

function selos(mensagem: HTMLElement): string[] {
  return within(mensagem)
    .getAllByRole("listitem")
    .filter((li) => li.closest(".selos"))
    .map((li) => li.textContent?.replace(/\s+/g, " ").trim() ?? "");
}

describe("US2 — quem respondeu", () => {
  it("suporte geral: Orquestrador, assunto Suporte geral, sem especialistas", async () => {
    const msg = await responderCom(cenarios.suporte);
    expect(within(msg).getByText("Respondido por: Atendimento (Orquestrador)")).toBeInTheDocument();
    expect(selos(msg)).toEqual(["Assunto: Suporte geral"]);
  });

  it("segurança: especialista em segurança com consulta concluída", async () => {
    const msg = await responderCom(cenarios.seguranca);
    expect(
      within(msg).getByText("Respondido por: Especialista em Segurança da Informação"),
    ).toBeInTheDocument();
    expect(selos(msg)).toEqual([
      "Assunto: Segurança da informação",
      "✓ Especialista em Segurança da Informação: Concluída",
    ]);
  });

  it("comercial: especialista comercial", async () => {
    const msg = await responderCom(cenarios.comercial);
    expect(within(msg).getByText("Respondido por: Especialista Comercial")).toBeInTheDocument();
    expect(selos(msg)).toContain("✓ Especialista Comercial: Concluída");
  });

  it("múltiplos assuntos: os dois especialistas", async () => {
    const msg = await responderCom(cenarios.multipla);
    expect(
      within(msg).getByText(
        "Respondido por: Especialista em Segurança da Informação e Especialista Comercial",
      ),
    ).toBeInTheDocument();
    expect(selos(msg)[0]).toBe("Assunto: Múltiplos assuntos");
  });

  it("recusa de pedido indevido: o especialista que recusou", async () => {
    const msg = await responderCom(cenarios.recusa);
    expect(
      within(msg).getByText("Respondido por: Especialista em Segurança da Informação"),
    ).toBeInTheDocument();
    expect(selos(msg)).toContain("⦸ Especialista em Segurança da Informação: Recusada");
  });

  it("especialista fora do domínio: Orquestrador respondeu e o especialista aparece consultado", async () => {
    const msg = await responderCom(cenarios.foraDominio);
    expect(within(msg).getByText("Respondido por: Atendimento (Orquestrador)")).toBeInTheDocument();
    expect(selos(msg)).toContain("⦸ Especialista em Segurança da Informação: Recusada");
  });

  it("agente e categoria desconhecidos usam o nome recebido", async () => {
    const msg = await responderCom(cenarios.desconhecido);
    expect(within(msg).getByText("Respondido por: legal-agent")).toBeInTheDocument();
    expect(selos(msg)).toEqual(["Assunto: juridico", "✓ legal-agent: Concluída"]);
  });

  it("detalhes do atendimento: tempos, habilidades e identificadores", async () => {
    const msg = await responderCom(cenarios.seguranca);
    const detalhes = within(msg).getByText("Detalhes do atendimento").closest("details")!;
    const d = within(detalhes);
    expect(d.getByText("Atendimento (Orquestrador)")).toBeInTheDocument();
    expect(d.getByText("Respondeu diretamente · 1,2 s")).toBeInTheDocument();
    expect(d.getByText("Concluída · 6,2 s · habilidade protecao-dados")).toBeInTheDocument();
    expect(d.getByText("6f1c1b0e-2b7a-4d2f-9a51-2f0c3c9e8a10")).toBeInTheDocument();
    // correlation id enviado pela SPA e ecoado pelo Orquestrador
    const cid = d.getByTestId("correlation-id").textContent ?? "";
    expect(cid).toMatch(/^[0-9a-f-]{36}$/);
    expect(screen.getByRole("log")).toBeInTheDocument();
  });
});
