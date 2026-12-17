import type { MensagemUsuario } from "../domain/chatReducer";

/** Pergunta enviada pelo usuário (texto puro, quebras de linha preservadas). */
export function UserMessage({ mensagem }: { mensagem: MensagemUsuario }) {
  return (
    <article className="msg msg--usuario" aria-label="Pergunta enviada">
      {mensagem.texto}
    </article>
  );
}
