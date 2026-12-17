/** T034 — US3: avisos de atendimento parcial/não concluído e erros com "Tentar novamente". */
import { act, screen, waitFor, within } from "@testing-library/react";
import { HttpResponse, http } from "msw";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ATENDIMENTOS, atendimento, cenarios, problema } from "../mocks/handlers";
import { server } from "../mocks/server";
import { informarNome, perguntar, renderApp, ultimaResposta } from "./helpers";

async function erroApos(handler: Parameters<typeof server.use>[0], pergunta = "Oi?") {
  server.use(handler);
  const r = renderApp();
  await informarNome(r.user);
  await perguntar(r.user, pergunta);
  const erro = await screen.findByRole("article", { name: "Erro no atendimento" });
  return { ...r, erro };
}

afterEach(() => vi.useRealTimers());

describe("US3 — status do atendimento", () => {
  it("parcial: aviso visível e conteúdo mantido", async () => {
    server.use(atendimento(cenarios.parcial));
    const { user } = renderApp();
    await informarNome(user);
    await perguntar(user, "ISO e planos?");
    const msg = await ultimaResposta();
    expect(
      within(msg).getByText(
        "Atendimento parcial: parte da sua pergunta pode não ter sido respondida.",
      ),
    ).toBeInTheDocument();
    expect(within(msg).getByText(/os dados são criptografados/)).toBeInTheDocument();
    expect(within(msg).getByText(/Especialista Comercial: Indisponível/)).toBeInTheDocument();
  });

  it("falha: aviso de não concluído, mensagem e próximos passos", async () => {
    server.use(atendimento(cenarios.falha));
    const { user } = renderApp();
    await informarNome(user);
    await perguntar(user, "Os dados são criptografados?");
    const msg = await ultimaResposta();
    expect(within(msg).getByText("Atendimento não concluído.")).toBeInTheDocument();
    expect(
      within(msg).getByText(/não consegui consultar a área especializada/),
    ).toBeInTheDocument();
    expect(within(msg).getByText("Tente novamente em alguns minutos.")).toBeInTheDocument();
  });
});

describe("US3 — erros de comunicação", () => {
  it.each([
    [
      problema(503),
      "O atendimento está temporariamente indisponível. Tente novamente em instantes.",
    ],
    [problema(500), "Ocorreu um erro inesperado no atendimento."],
    [problema(401), "Acesso ao atendimento não autorizado. Avise o administrador."],
    [problema(429), "Muitas perguntas em sequência. Aguarde alguns segundos e tente de novo."],
    [
      http.post(ATENDIMENTOS, () => HttpResponse.error()),
      "Sem conexão com o atendimento. Verifique sua internet.",
    ],
    [
      http.post(ATENDIMENTOS, () => HttpResponse.json({ x: 1 })),
      "Recebemos uma resposta inesperada do atendimento.",
    ],
  ])("mostra a mensagem amigável sem detalhes técnicos (%#)", async (handler, texto) => {
    const { erro } = await erroApos(handler);
    expect(within(erro).getByText(texto)).toBeInTheDocument();
    expect(erro.textContent).not.toMatch(/stacktrace|detalhe técnico/);
    expect(within(erro).getByRole("button", { name: "Tentar novamente" })).toBeEnabled();
    // continua utilizável
    expect(screen.getByLabelText("Sua pergunta")).toBeEnabled();
  });

  it("422 explica o campo afetado e não oferece reenvio", async () => {
    const { erro } = await erroApos(
      problema(422, { errors: [{ campo: "pergunta", mensagem: "muito longa" }] }),
    );
    expect(
      within(erro).getByText("Não foi possível enviar: verifique a pergunta."),
    ).toBeInTheDocument();
    expect(within(erro).queryByRole("button", { name: "Tentar novamente" })).toBeNull();
  });

  it("Tentar novamente reenvia a mesma pergunta com novo correlation id, sem duplicá-la", async () => {
    const ids: string[] = [];
    let chamadas = 0;
    server.use(
      http.post(ATENDIMENTOS, async ({ request }) => {
        chamadas += 1;
        ids.push(request.headers.get("X-Correlation-ID") ?? "");
        const corpo = (await request.json()) as { pergunta: string };
        expect(corpo.pergunta).toBe("Minha pergunta");
        if (chamadas === 1) return HttpResponse.json({}, { status: 503 });
        return HttpResponse.json(cenarios.suporte());
      }),
    );
    const { user } = renderApp();
    await informarNome(user);
    await perguntar(user, "Minha pergunta");
    const erro = await screen.findByRole("article", { name: "Erro no atendimento" });
    await user.click(within(erro).getByRole("button", { name: "Tentar novamente" }));
    await ultimaResposta();

    expect(screen.queryByRole("article", { name: "Erro no atendimento" })).toBeNull();
    expect(screen.getAllByRole("article", { name: "Pergunta enviada" })).toHaveLength(1);
    expect(ids).toHaveLength(2);
    expect(ids[0]).not.toBe(ids[1]);
  });

  it("tempo esgotado e aviso de demora após 10 s", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    server.use(atendimento(undefined, { atrasoMs: 120_000 }));
    const { user } = renderApp({ timers: true });
    await informarNome(user);
    await perguntar(user, "Demorada?");
    expect(screen.getByText("Preparando resposta…")).toBeInTheDocument();
    expect(screen.queryByText("Consultas a especialistas podem levar um pouco mais.")).toBeNull();

    await act(() => vi.advanceTimersByTimeAsync(10_500));
    expect(
      screen.getByText("Consultas a especialistas podem levar um pouco mais."),
    ).toBeInTheDocument();

    await act(() => vi.advanceTimersByTimeAsync(50_000));
    await waitFor(() =>
      expect(screen.getByText("O atendimento demorou mais que o esperado.")).toBeInTheDocument(),
    );
    expect(screen.queryByText("Preparando resposta…")).toBeNull();
  });
});
