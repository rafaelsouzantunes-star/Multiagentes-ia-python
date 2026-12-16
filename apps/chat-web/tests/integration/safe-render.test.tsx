/** T022 — conteúdo da resposta nunca é executado como código (SC-007). */
import { screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { atendimento, cenarios } from "../mocks/handlers";
import { server } from "../mocks/server";
import { informarNome, perguntar, renderApp, ultimaResposta } from "./helpers";

const MALICIOSO = [
  "Olá! <script>window.__pwned = true</script>",
  '<img src="x" onerror="window.__pwned = true">',
  "[clique aqui](javascript:window.__pwned=true)",
  "<b>negrito html</b>",
].join("\n\n");

describe("renderização segura", () => {
  it("HTML e links javascript: aparecem como texto, sem execução", async () => {
    const alerta = vi.spyOn(window, "alert").mockImplementation(() => undefined);
    server.use(atendimento(() => ({ ...cenarios.suporte(), resposta: MALICIOSO })));
    const { user, container } = renderApp();
    await informarNome(user);
    await perguntar(user, "teste");
    const resposta = await ultimaResposta();

    expect(container.querySelector("script")).toBeNull();
    expect(container.querySelector("img")).toBeNull();
    expect(container.querySelector("b")).toBeNull();
    expect(
      within(resposta).getByText(/<script>window.__pwned = true<\/script>/),
    ).toBeInTheDocument();
    const link = within(resposta).queryByRole("link", { name: "clique aqui" });
    expect(link?.getAttribute("href") ?? "").not.toMatch(/^javascript:/i);
    expect((window as unknown as { __pwned?: boolean }).__pwned).toBeUndefined();
    expect(alerta).not.toHaveBeenCalled();
    expect(screen.getByRole("log")).toBeInTheDocument();
  });

  it("links externos abrem em nova aba sem acesso ao opener", async () => {
    server.use(
      atendimento(() => ({
        ...cenarios.suporte(),
        resposta: "Veja [o portal](https://portal.example).",
      })),
    );
    const { user } = renderApp();
    await informarNome(user);
    await perguntar(user, "link");
    const link = within(await ultimaResposta()).getByRole("link", { name: "o portal" });
    expect(link).toHaveAttribute("target", "_blank");
    expect(link).toHaveAttribute("rel", "noopener noreferrer");
  });
});
