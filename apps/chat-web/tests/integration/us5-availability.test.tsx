/** T041 — US5: disponibilidade dos especialistas, sem afetar o chat. */
import { act, screen, waitFor, within } from "@testing-library/react";
import { HttpResponse, http } from "msw";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ESPECIALISTAS, especialistas, especialistasPadrao } from "../mocks/handlers";
import { server } from "../mocks/server";
import { informarNome, perguntar, renderApp, ultimaResposta } from "./helpers";

function painel() {
  return screen.getByRole("region", { name: "Disponibilidade dos especialistas" });
}

afterEach(() => vi.useRealTimers());

describe("US5 — disponibilidade", () => {
  it("lista os especialistas disponíveis", async () => {
    renderApp();
    await waitFor(() =>
      expect(
        within(painel()).getByText("Especialista em Segurança da Informação: disponível"),
      ).toBeInTheDocument(),
    );
    expect(within(painel()).getByText("Especialista Comercial: disponível")).toBeInTheDocument();
  });

  it("botão Atualizar disponibilidade busca de novo", async () => {
    const { user } = renderApp();
    await within(painel()).findByText("Especialista Comercial: disponível");
    server.use(
      especialistas([
        especialistasPadrao[0]!,
        { ...especialistasPadrao[1]!, disponibilidade: "indisponivel" },
      ]),
    );
    await user.click(screen.getByRole("button", { name: "Atualizar disponibilidade" }));
    expect(
      await within(painel()).findByText("Especialista Comercial: indisponível"),
    ).toBeInTheDocument();
  });

  it("atualiza automaticamente a cada 60 s", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    let chamadas = 0;
    server.use(
      http.get(ESPECIALISTAS, () => {
        chamadas += 1;
        return HttpResponse.json(especialistasPadrao);
      }),
    );
    renderApp({ timers: true });
    await waitFor(() => expect(chamadas).toBe(1));
    await act(() => vi.advanceTimersByTimeAsync(60_000));
    await waitFor(() => expect(chamadas).toBe(2));
  });

  it("falha na consulta mostra desconhecido e o chat continua funcionando", async () => {
    server.use(http.get(ESPECIALISTAS, () => new HttpResponse(null, { status: 503 })));
    const { user } = renderApp();
    expect(
      await within(painel()).findByText("Disponibilidade dos especialistas: desconhecida"),
    ).toBeInTheDocument();
    await informarNome(user);
    await perguntar(user, "Como redefino minha senha?");
    expect(await ultimaResposta()).toBeInTheDocument();
  });
});
