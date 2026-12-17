import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";

import App from "../../src/App";

/** Renderiza a aplicação e devolve o `user` do user-event. */
export function renderApp(opcoes: { timers?: boolean } = {}) {
  const user = userEvent.setup(
    opcoes.timers ? { advanceTimers: (ms) => vi.advanceTimersByTime(ms) } : {},
  );
  const resultado = render(<App />);
  return { user, ...resultado };
}

/** Informa o nome na tela de identificação. */
export async function informarNome(user: ReturnType<typeof userEvent.setup>, nome = "Maria") {
  await user.type(screen.getByLabelText("Seu nome"), nome);
  await user.click(screen.getByRole("button", { name: "Começar" }));
}

/** Digita e envia uma pergunta pelo botão. */
export async function perguntar(user: ReturnType<typeof userEvent.setup>, texto: string) {
  await user.type(screen.getByLabelText("Sua pergunta"), texto);
  await user.click(screen.getByRole("button", { name: "Enviar" }));
}

/** Aguarda a próxima resposta do atendimento (última mensagem do tipo atendimento). */
export async function ultimaResposta(): Promise<HTMLElement> {
  const respostas = await screen.findAllByRole("article", { name: /Resposta do atendimento/ });
  return respostas.at(-1)!;
}
