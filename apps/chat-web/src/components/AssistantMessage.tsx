import Markdown, { type Components } from "react-markdown";

import { avisoStatus } from "../domain/agents";
import type { MensagemAtendimento } from "../domain/chatReducer";
import { AgentBadges } from "./AgentBadges";
import { ResponseDetails } from "./ResponseDetails";

// Links sempre em nova aba, sem acesso ao opener. HTML bruto no texto NÃO é interpretado
// (react-markdown sem rehype-raw) e URLs perigosas são neutralizadas (research.md R5).
const componentes: Components = {
  a: ({ href, children }) => (
    <a href={href} target="_blank" rel="noopener noreferrer">
      {children}
    </a>
  ),
};

/** Resposta do Orquestrador (FR-006). */
export function AssistantMessage({ mensagem }: { mensagem: MensagemAtendimento }) {
  const { resposta } = mensagem;
  const aviso = avisoStatus(resposta.status);
  return (
    <article className="msg msg--atendimento" aria-label="Resposta do atendimento">
      <AgentBadges resposta={resposta} />
      {aviso && (
        <p className={`aviso${resposta.status === "falha" ? " aviso--falha" : ""}`}>{aviso}</p>
      )}
      <div className="msg__texto">
        <Markdown components={componentes}>{resposta.resposta}</Markdown>
      </div>
      {resposta.proximos_passos.length > 0 && (
        <section className="passos" aria-label="Próximos passos">
          <h3>Próximos passos</h3>
          <ul>
            {resposta.proximos_passos.map((passo, i) => (
              <li key={i}>{passo}</li>
            ))}
          </ul>
        </section>
      )}
      <ResponseDetails resposta={resposta} />
    </article>
  );
}
