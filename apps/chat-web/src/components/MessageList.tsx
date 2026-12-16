import { useEffect, useRef } from "react";

import type { Mensagem } from "../domain/chatReducer";
import { AssistantMessage } from "./AssistantMessage";
import { ErrorMessage } from "./ErrorMessage";
import { TypingIndicator } from "./TypingIndicator";
import { UserMessage } from "./UserMessage";

type Props = {
  mensagens: Mensagem[];
  ocupado: boolean;
  demorando: boolean;
  onTentarNovamente: (perguntaId: string) => void;
};

/** Conversa (FR-017, FR-022): região `log` anunciada a leitores de tela, rola para o fim. */
export function MessageList({ mensagens, ocupado, demorando, onTentarNovamente }: Props) {
  const fim = useRef<HTMLDivElement>(null);

  useEffect(() => {
    fim.current?.scrollIntoView({ block: "end" });
  }, [mensagens.length, ocupado, demorando]);

  return (
    <div className="conversa" role="log" aria-live="polite" aria-label="Conversa">
      {mensagens.length === 0 && !ocupado && (
        <p className="conversa__vazia">
          Pergunte sobre suporte, segurança da informação ou nossos produtos e planos.
        </p>
      )}
      {mensagens.map((m) => {
        if (m.tipo === "usuario") return <UserMessage key={m.id} mensagem={m} />;
        if (m.tipo === "atendimento") return <AssistantMessage key={m.id} mensagem={m} />;
        return (
          <ErrorMessage
            key={m.id}
            mensagem={m}
            podeTentar={!ocupado}
            onTentarNovamente={() => onTentarNovamente(m.perguntaId)}
          />
        );
      })}
      {ocupado && <TypingIndicator demorando={demorando} />}
      <div ref={fim} />
    </div>
  );
}
