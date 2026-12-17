import { useCallback, useEffect, useReducer, useRef, useState } from "react";

import { FalhaAtendimento, enviarPergunta } from "../api/orchestratorClient";
import {
  carregarEstado,
  chatReducer,
  novosIds,
  salvarEstado,
  validarPergunta,
} from "../domain/chatReducer";

export const AVISO_DEMORA_MS = 10_000;

/** Orquestra o estado da conversa e as chamadas ao Orquestrador. */
export function useChat() {
  const [state, dispatch] = useReducer(chatReducer, undefined, carregarEstado);
  // Id da pergunta cuja espera passou de 10 s (o aviso vale só enquanto ela estiver pendente).
  const [demoraDe, setDemoraDe] = useState<string | null>(null);
  const montado = useRef(true);

  useEffect(() => {
    montado.current = true;
    return () => {
      montado.current = false;
    };
  }, []);

  useEffect(() => salvarEstado(state), [state]);

  // FR-020: após 10 s de espera, avisa que especialistas podem demorar mais.
  useEffect(() => {
    const pendente = state.pendente;
    if (!pendente) return undefined;
    const timer = setTimeout(() => setDemoraDe(pendente), AVISO_DEMORA_MS);
    return () => clearTimeout(timer);
  }, [state.pendente]);
  const demorando = state.pendente !== null && demoraDe === state.pendente;

  const executar = useCallback(
    async (perguntaId: string, texto: string, correlationId: string, nome: string) => {
      try {
        const resposta = await enviarPergunta({ nome, pergunta: texto, correlationId });
        if (!montado.current) return;
        dispatch({
          tipo: "receberResposta",
          id: crypto.randomUUID(),
          perguntaId,
          resposta,
          agora: new Date().toISOString(),
        });
      } catch (erro) {
        if (!montado.current) return;
        const falha =
          erro instanceof FalhaAtendimento ? erro : new FalhaAtendimento("erro_interno");
        dispatch({
          tipo: "receberErro",
          id: crypto.randomUUID(),
          perguntaId,
          falha: falha.tipo,
          campos: falha.campos,
          correlationId: falha.correlationId ?? correlationId,
        });
      }
    },
    [],
  );

  const enviar = useCallback(
    (texto: string): boolean => {
      if (!state.nome || state.pendente || validarPergunta(texto)) return false;
      const { id, correlationId } = novosIds();
      dispatch({ tipo: "enviar", id, texto, correlationId, agora: new Date().toISOString() });
      void executar(id, texto.trim(), correlationId, state.nome);
      return true;
    },
    [state.nome, state.pendente, executar],
  );

  const tentarNovamente = useCallback(
    (perguntaId: string) => {
      const pergunta = state.mensagens.find((m) => m.tipo === "usuario" && m.id === perguntaId);
      if (!pergunta || pergunta.tipo !== "usuario" || !state.nome || state.pendente) return;
      const { correlationId } = novosIds();
      dispatch({ tipo: "tentarNovamente", perguntaId, correlationId });
      void executar(perguntaId, pergunta.texto, correlationId, state.nome);
    },
    [state.mensagens, state.nome, state.pendente, executar],
  );

  return {
    state,
    demorando,
    enviar,
    tentarNovamente,
    definirNome: (nome: string) => dispatch({ tipo: "definirNome", nome }),
    trocarNome: () => dispatch({ tipo: "trocarNome" }),
    novaConversa: () => dispatch({ tipo: "novaConversa" }),
  };
}
