import { useEffect, useId, useRef, useState, type FormEvent, type KeyboardEvent } from "react";

import { MAX_PERGUNTA, validarPergunta } from "../domain/chatReducer";

type Props = {
  ocupado: boolean;
  /** Devolve `true` se a pergunta foi aceita para envio. */
  onEnviar: (texto: string) => boolean;
};

/** Caixa de mensagem (FR-002): contador, Enter envia, Shift+Enter quebra linha. */
export function Composer({ ocupado, onEnviar }: Props) {
  const [texto, setTexto] = useState("");
  const campo = useRef<HTMLTextAreaElement>(null);
  const campoId = useId();
  const infoId = useId();

  const tamanho = texto.trim().length;
  const excedido = tamanho > MAX_PERGUNTA;
  const invalido = validarPergunta(texto) !== null;

  // Foco no campo ao abrir o chat e sempre que um atendimento termina.
  useEffect(() => {
    if (!ocupado) campo.current?.focus();
  }, [ocupado]);

  function enviar() {
    if (ocupado || invalido) return;
    if (onEnviar(texto)) setTexto("");
  }

  function aoSubmeter(evento: FormEvent) {
    evento.preventDefault();
    enviar();
  }

  function aoTeclar(evento: KeyboardEvent<HTMLTextAreaElement>) {
    if (evento.key === "Enter" && !evento.shiftKey && !evento.nativeEvent.isComposing) {
      evento.preventDefault();
      enviar();
    }
  }

  return (
    <form className="composer" onSubmit={aoSubmeter}>
      <label htmlFor={campoId} className="sr-only">
        Sua pergunta
      </label>
      <textarea
        id={campoId}
        ref={campo}
        className="campo"
        rows={2}
        placeholder="Digite sua pergunta…"
        value={texto}
        aria-describedby={infoId}
        aria-invalid={excedido ? true : undefined}
        onChange={(e) => setTexto(e.target.value)}
        onKeyDown={aoTeclar}
      />
      <button type="submit" className="botao botao--primario" disabled={ocupado || invalido}>
        Enviar
      </button>
      <div id={infoId} className="composer__info">
        <span>
          {excedido
            ? `Limite de ${MAX_PERGUNTA} caracteres excedido.`
            : "Enter envia · Shift+Enter quebra linha"}
        </span>
        <span className={excedido ? "composer__contador--excedido" : undefined}>
          {tamanho}/{MAX_PERGUNTA}
        </span>
      </div>
    </form>
  );
}
