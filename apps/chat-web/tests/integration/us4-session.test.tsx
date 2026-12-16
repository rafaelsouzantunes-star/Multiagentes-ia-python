/** T038 — US4: próximos passos, sessão preservada, nova conversa e troca de nome. */
import { screen, within } from "@testing-library/react";
import { HttpResponse, http } from "msw";
import { describe, expect, it, vi } from "vitest";

import { salvarEstado } from "../../src/domain/chatReducer";
import { ATENDIMENTOS, atendimento, cenarios } from "../mocks/handlers";
import { server } from "../mocks/server";
import { informarNome, perguntar, renderApp, ultimaResposta } from "./helpers";

describe("US4 — sessão e próximos passos", () => {
  it("mostra os próximos passos como lista separada", async () => {
    server.use(atendimento(cenarios.comercial));
    const { user } = renderApp();
    await informarNome(user);
    await perguntar(user, "Quais planos?");
    const msg = await ultimaResposta();
    const passos = within(msg).getByRole("region", { name: "Próximos passos" });
    expect(
      within(passos)
        .getAllByRole("listitem")
        .map((li) => li.textContent),
    ).toEqual(["Agende uma demonstração.", "Solicite uma proposta."]);
  });

  it("recarregar a página mantém nome e conversa", async () => {
    const { user, unmount } = renderApp();
    await informarNome(user, "Carla");
    await perguntar(user, "Como redefino minha senha?");
    await ultimaResposta();
    unmount();

    renderApp();
    expect(screen.getByText("Olá, Carla")).toBeInTheDocument();
    expect(screen.getByText("Como redefino minha senha?")).toBeInTheDocument();
    expect(screen.getAllByRole("article", { name: "Resposta do atendimento" })).toHaveLength(1);
  });

  it("envio interrompido pelo recarregamento vira erro com reenvio", async () => {
    salvarEstado({
      versao: 1,
      nome: "Maria",
      pendente: "p1",
      mensagens: [
        {
          tipo: "usuario",
          id: "p1",
          texto: "Pergunta perdida",
          correlationId: "c1",
          enviadaEm: "2026-12-14T14:00:00Z",
          estado: "enviando",
        },
      ],
    });
    const { user } = renderApp();
    const erro = screen.getByRole("article", { name: "Erro no atendimento" });
    expect(within(erro).getByText("O envio foi interrompido.")).toBeInTheDocument();
    await user.click(within(erro).getByRole("button", { name: "Tentar novamente" }));
    await ultimaResposta();
  });

  it("Nova conversa pede confirmação, limpa o histórico e mantém o nome", async () => {
    const confirmar = vi.spyOn(window, "confirm");
    const { user } = renderApp();
    await informarNome(user);
    await perguntar(user, "Pergunta antiga");
    await ultimaResposta();

    confirmar.mockReturnValueOnce(false);
    await user.click(screen.getByRole("button", { name: "Nova conversa" }));
    expect(screen.getByText("Pergunta antiga")).toBeInTheDocument();

    confirmar.mockReturnValueOnce(true);
    await user.click(screen.getByRole("button", { name: "Nova conversa" }));
    expect(screen.queryByText("Pergunta antiga")).toBeNull();
    expect(screen.getByText("Olá, Maria")).toBeInTheDocument();
    expect(confirmar).toHaveBeenCalledTimes(2);
  });

  it("Trocar nome volta à identificação e as próximas perguntas usam o novo nome", async () => {
    const nomes: string[] = [];
    server.use(
      http.post(ATENDIMENTOS, async ({ request }) => {
        const corpo = (await request.json()) as { nome: string };
        nomes.push(corpo.nome);
        return HttpResponse.json({ ...cenarios.suporte(), nome: corpo.nome });
      }),
    );
    const { user } = renderApp();
    await informarNome(user, "Maria");
    await perguntar(user, "Primeira");
    await ultimaResposta();

    await user.click(screen.getByRole("button", { name: "Trocar nome" }));
    const campo = screen.getByLabelText("Seu nome");
    expect(campo).toHaveValue("");
    await informarNome(user, "Joana");
    expect(screen.getByText("Olá, Joana")).toBeInTheDocument();
    expect(screen.getByText("Primeira")).toBeInTheDocument();
    await perguntar(user, "Segunda");
    await screen.findAllByRole("article", { name: "Resposta do atendimento" });
    await vi.waitFor(() => expect(nomes).toEqual(["Maria", "Joana"]));
  });
});
