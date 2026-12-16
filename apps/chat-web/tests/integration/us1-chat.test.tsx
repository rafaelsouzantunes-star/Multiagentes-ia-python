/** T021 — US1: conversar com o atendimento em formato de chat. */
import { screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { atendimento, cenarios } from "../mocks/handlers";
import { server } from "../mocks/server";
import { informarNome, perguntar, renderApp, ultimaResposta } from "./helpers";

describe("US1 — chat", () => {
  it("pede o nome antes de permitir perguntas", async () => {
    const { user } = renderApp();
    expect(screen.getByRole("heading", { name: "Como podemos te chamar?" })).toBeInTheDocument();
    expect(screen.queryByLabelText("Sua pergunta")).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Começar" }));
    expect(screen.getByText("Informe um nome com até 100 caracteres.")).toBeInTheDocument();

    await informarNome(user, "Maria");
    expect(screen.getByText("Olá, Maria")).toBeInTheDocument();
    expect(screen.getByLabelText("Sua pergunta")).toBeInTheDocument();
  });

  it("envia pelo botão, mostra a pergunta na hora e depois a resposta", async () => {
    server.use(atendimento(undefined, { atrasoMs: 50 }));
    const { user } = renderApp();
    await informarNome(user);
    await perguntar(user, "Como redefino minha senha do portal?");

    const log = screen.getByRole("log");
    expect(within(log).getByText("Como redefino minha senha do portal?")).toBeInTheDocument();
    expect(screen.getByLabelText("Sua pergunta")).toHaveValue("");
    expect(screen.getByText("Preparando resposta…")).toBeInTheDocument();

    const resposta = await ultimaResposta();
    expect(within(resposta).getByText(/Olá, Maria!/)).toBeInTheDocument();
    // Markdown: **Esqueci minha senha** vira negrito
    expect(within(resposta).getByText("Esqueci minha senha").tagName).toBe("STRONG");
    await waitFor(() => expect(screen.queryByText("Preparando resposta…")).not.toBeInTheDocument());
    expect(screen.getByLabelText("Sua pergunta")).toHaveFocus();
  });

  it("Enter envia e Shift+Enter quebra a linha", async () => {
    const { user } = renderApp();
    await informarNome(user);
    const campo = screen.getByLabelText("Sua pergunta");
    await user.type(campo, "Linha 1{Shift>}{Enter}{/Shift}Linha 2");
    expect(campo).toHaveValue("Linha 1\nLinha 2");
    await user.keyboard("{Enter}");
    await ultimaResposta();
    expect(within(screen.getByRole("log")).getByText(/Linha 1\s+Linha 2/)).toBeInTheDocument();
  });

  it("não envia vazio nem só espaços", async () => {
    const { user } = renderApp();
    await informarNome(user);
    const enviar = screen.getByRole("button", { name: "Enviar" });
    expect(enviar).toBeDisabled();
    await user.type(screen.getByLabelText("Sua pergunta"), "    ");
    expect(enviar).toBeDisabled();
    await user.keyboard("{Enter}");
    expect(screen.queryAllByRole("article")).toHaveLength(0);
  });

  it("mostra o contador e bloqueia acima de 2000 caracteres", async () => {
    const { user } = renderApp();
    await informarNome(user);
    const campo = screen.getByLabelText("Sua pergunta");
    await user.type(campo, "Oi");
    expect(screen.getByText("2/2000")).toBeInTheDocument();
    await user.clear(campo);
    await user.click(campo);
    await user.paste("p".repeat(2001));
    expect(screen.getByText("2001/2000")).toBeInTheDocument();
    expect(screen.getByText("Limite de 2000 caracteres excedido.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Enviar" })).toBeDisabled();
  });

  it("bloqueia novo envio enquanto há atendimento em andamento", async () => {
    server.use(atendimento(() => cenarios.suporte(), { atrasoMs: 200 }));
    const { user } = renderApp();
    await informarNome(user);
    await perguntar(user, "Primeira pergunta");
    await user.type(screen.getByLabelText("Sua pergunta"), "Segunda");
    expect(screen.getByRole("button", { name: "Enviar" })).toBeDisabled();
    await user.keyboard("{Enter}");
    expect(within(screen.getByRole("log")).queryByText("Segunda")).not.toBeInTheDocument();
    await ultimaResposta();
    expect(screen.getByRole("button", { name: "Enviar" })).toBeEnabled();
  });

  it("mantém a ordem pergunta → resposta em várias trocas e rola para a última", async () => {
    const { user } = renderApp();
    await informarNome(user);
    await perguntar(user, "Pergunta 1");
    await ultimaResposta();
    await perguntar(user, "Pergunta 2");
    await waitFor(() =>
      expect(screen.getAllByRole("article", { name: /Resposta do atendimento/ })).toHaveLength(2),
    );
    const itens = within(screen.getByRole("log")).getAllByRole("article");
    expect(itens.map((i) => i.getAttribute("aria-label"))).toEqual([
      "Pergunta enviada",
      "Resposta do atendimento",
      "Pergunta enviada",
      "Resposta do atendimento",
    ]);
  });
});
