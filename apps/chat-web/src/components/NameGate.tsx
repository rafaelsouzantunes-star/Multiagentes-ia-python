import { useId, useState, type FormEvent } from "react";

import { validarNome } from "../domain/chatReducer";

type Props = { nomeAtual?: string | null; onConfirmar: (nome: string) => void };

/** Identificação (FR-001): pede o nome antes do primeiro envio. */
export function NameGate({ nomeAtual, onConfirmar }: Props) {
  const [nome, setNome] = useState(nomeAtual ?? "");
  const [erro, setErro] = useState<string | null>(null);
  const campoId = useId();
  const erroId = useId();

  function confirmar(evento: FormEvent) {
    evento.preventDefault();
    const problema = validarNome(nome);
    setErro(problema);
    if (!problema) onConfirmar(nome.trim());
  }

  return (
    <main className="nome">
      <form onSubmit={confirmar} noValidate>
        <h2>Como podemos te chamar?</h2>
        <label htmlFor={campoId}>Seu nome</label>
        <input
          id={campoId}
          className="campo"
          value={nome}
          autoComplete="given-name"
          aria-invalid={erro ? true : undefined}
          aria-describedby={erro ? erroId : undefined}
          onChange={(e) => setNome(e.target.value)}
        />
        {erro && (
          <p id={erroId} role="alert" className="erro-campo">
            {erro}
          </p>
        )}
        <button type="submit" className="botao botao--primario">
          Começar
        </button>
      </form>
    </main>
  );
}
