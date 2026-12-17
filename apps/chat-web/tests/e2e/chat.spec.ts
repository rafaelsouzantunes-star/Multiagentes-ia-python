/** T048 — smoke e2e da interface contra os agentes reais (Docker Compose + OpenAI). */
import { expect, test, type Page } from "@playwright/test";

async function entrar(page: Page, nome = "Maria") {
  await page.goto("/");
  await page.getByLabel("Seu nome").fill(nome);
  await page.getByRole("button", { name: "Começar" }).click();
}

async function perguntar(page: Page, texto: string) {
  const antes = await page.getByRole("article", { name: "Resposta do atendimento" }).count();
  await page.getByLabel("Sua pergunta").fill(texto);
  await page.keyboard.press("Enter");
  const resposta = page.getByRole("article", { name: "Resposta do atendimento" }).nth(antes);
  await expect(resposta).toBeVisible();
  return resposta;
}

test("suporte geral respondido pelo Orquestrador", async ({ page }) => {
  await entrar(page);
  await expect(page.getByText("Especialista Comercial: disponível")).toBeVisible();
  const resposta = await perguntar(page, "Como redefino minha senha do portal?");
  await expect(resposta.getByText("Respondido por: Atendimento (Orquestrador)")).toBeVisible();
  await expect(resposta.getByText("Assunto: Suporte geral")).toBeVisible();
  await expect(resposta).toContainText("Maria");
});

test("pergunta de segurança respondida pelo especialista", async ({ page }) => {
  await entrar(page, "João");
  const resposta = await perguntar(page, "Os dados dos meus clientes são criptografados?");
  await expect(
    resposta.getByText("Respondido por: Especialista em Segurança da Informação"),
  ).toBeVisible();
  await expect(
    resposta.getByText(/Especialista em Segurança da Informação: Concluída/),
  ).toBeVisible();
});

test("tela de 360 px sem rolagem horizontal", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 740 });
  await entrar(page);
  await perguntar(page, "Quais planos vocês oferecem para o ERP?");
  const larguras = await page.evaluate(() => ({
    rolagem: document.documentElement.scrollWidth,
    janela: window.innerWidth,
  }));
  expect(larguras.rolagem).toBeLessThanOrEqual(larguras.janela);
});
