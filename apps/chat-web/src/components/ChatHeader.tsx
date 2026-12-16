import type { ReactNode } from "react";

type Props = {
  nome: string | null;
  onTrocarNome: () => void;
  onNovaConversa: () => void;
  /** Disponibilidade dos especialistas (US5). */
  children?: ReactNode;
};

/** Cabeçalho: saudação, ações de sessão (FR-019) e disponibilidade (FR-021). */
export function ChatHeader({ nome, onTrocarNome, onNovaConversa, children }: Props) {
  function novaConversa() {
    if (window.confirm("Começar uma nova conversa? O histórico atual será apagado.")) {
      onNovaConversa();
    }
  }

  return (
    <header className="header">
      <div>
        <h1>Atendimento</h1>
        {nome && <p className="header__saudacao">Olá, {nome}</p>}
      </div>
      {nome && (
        <div className="header__acoes">
          <button type="button" className="botao" onClick={onTrocarNome}>
            Trocar nome
          </button>
          <button type="button" className="botao" onClick={novaConversa}>
            Nova conversa
          </button>
        </div>
      )}
      {children}
    </header>
  );
}
