/** Regra "quem respondeu" (data-model.md, seção "Quem respondeu" — FR-007). */
import type { AgenteConsultado, RespostaEstruturada } from "../api/schemas";

export const ORQUESTRADOR = "orquestrador";

const CATEGORIAS_DE_ESPECIALISTA = new Set(["seguranca_informacao", "comercial", "multipla"]);

export type QuemRespondeu = {
  /** Nomes técnicos de quem produziu a resposta. */
  respondentes: string[];
  /** Especialistas consultados (todos os agentes exceto o Orquestrador), com seu estado. */
  consultados: AgenteConsultado[];
};

export function quemRespondeu(resposta: RespostaEstruturada): QuemRespondeu {
  const consultados = resposta.agentes.filter((a) => a.agente !== ORQUESTRADOR);

  const concluidos = consultados.filter((a) => a.estado === "COMPLETED");
  if (concluidos.length > 0) {
    return { respondentes: concluidos.map((a) => a.agente), consultados };
  }

  // Recusa de pedido indevido: a categoria de especialista é mantida pelo Orquestrador.
  // Recusa por "fora do domínio" faz o Orquestrador responder (categoria vira suporte geral).
  const recusaram = consultados.filter((a) => a.estado === "REJECTED");
  if (recusaram.length > 0 && CATEGORIAS_DE_ESPECIALISTA.has(resposta.categoria)) {
    return { respondentes: recusaram.map((a) => a.agente), consultados };
  }

  return { respondentes: [ORQUESTRADOR], consultados };
}
