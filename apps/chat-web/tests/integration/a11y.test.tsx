/** T044 — acessibilidade automatizada (axe) e navegação por teclado (FR-022, SC-006). */
import { screen, waitFor } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { axe } from "vitest-axe";

import { atendimento, cenarios, problema } from "../mocks/handlers";
import { server } from "../mocks/server";
import { informarNome, perguntar, renderApp, ultimaResposta } from "./helpers";

async function violacoesGraves(container: HTMLElement): Promise<string[]> {
  const resultado = await axe(container, {
    // jsdom não calcula cores/layout; contraste é garantido pelas variáveis do tema (AA).
    rules: { "color-contrast": { enabled: false } },
  });
  return resultado.violations
    .filter((v) => v.impact === "serious" || v.impact === "critical")
    .map((v) => `${v.id}: ${v.help}`);
}

describe("acessibilidade", () => {
  it("tela de identificação", async () => {
    const { container } = renderApp();
    await screen.findByText(/Especialista Comercial: disponível/);
    expect(await violacoesGraves(container)).toEqual([]);
  });

  it("conversa com resposta, avisos e detalhes", async () => {
    server.use(atendimento(cenarios.parcial));
    const { user, container } = renderApp();
    await informarNome(user);
    await perguntar(user, "ISO e planos?");
    await ultimaResposta();
    expect(await violacoesGraves(container)).toEqual([]);
  });

  it("mensagem de erro", async () => {
    server.use(problema(503));
    const { user, container } = renderApp();
    await informarNome(user);
    await perguntar(user, "Oi?");
    await screen.findByRole("article", { name: "Erro no atendimento" });
    expect(await violacoesGraves(container)).toEqual([]);
  });

  it("todo o fluxo funciona só com teclado", async () => {
    const { user } = renderApp();
    await user.tab();
    // primeiro foco útil: campo de nome (antes, o botão de atualizar disponibilidade)
    while (document.activeElement !== screen.getByLabelText("Seu nome")) await user.tab();
    await user.keyboard("Maria{Enter}");
    await waitFor(() => expect(screen.getByLabelText("Sua pergunta")).toHaveFocus());
    await user.keyboard("Como redefino minha senha?{Enter}");
    await ultimaResposta();
    await waitFor(() => expect(screen.getByLabelText("Sua pergunta")).toHaveFocus());
    expect(screen.getByRole("log")).toHaveAttribute("aria-live", "polite");
  });
});
