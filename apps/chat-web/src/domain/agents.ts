/** Rótulos amigáveis (data-model.md, "Rótulos"). Valores desconhecidos usam o texto recebido. */

export type Tom = "sucesso" | "alerta" | "erro" | "info";
export type RotuloEstado = { texto: string; tom: Tom };

export const ROTULOS_AGENTE: Record<string, string> = {
  orquestrador: "Atendimento (Orquestrador)",
  "security-agent": "Especialista em Segurança da Informação",
  "commercial-agent": "Especialista Comercial",
};

export const ROTULOS_ESTADO: Record<string, RotuloEstado> = {
  DIRETO: { texto: "Respondeu diretamente", tom: "info" },
  COMPLETED: { texto: "Concluída", tom: "sucesso" },
  REJECTED: { texto: "Recusada", tom: "alerta" },
  FAILED: { texto: "Falhou", tom: "erro" },
  INDISPONIVEL: { texto: "Indisponível", tom: "erro" },
  CANCELED: { texto: "Cancelada", tom: "erro" },
  SUBMITTED: { texto: "Pendente", tom: "alerta" },
  WORKING: { texto: "Pendente", tom: "alerta" },
};

export const ROTULOS_CATEGORIA: Record<string, string> = {
  suporte_geral: "Suporte geral",
  seguranca_informacao: "Segurança da informação",
  comercial: "Comercial",
  multipla: "Múltiplos assuntos",
  fora_de_escopo: "Fora de escopo",
};

export const ROTULOS_STATUS: Record<string, string> = {
  concluido: "Atendimento concluído",
  parcial: "Atendimento parcial",
  falha: "Atendimento não concluído",
};

const AVISOS_STATUS: Record<string, string> = {
  parcial: "Atendimento parcial: parte da sua pergunta pode não ter sido respondida.",
  falha: "Atendimento não concluído.",
};

export const DISPONIBILIDADE: Record<string, string> = {
  disponivel: "disponível",
  indisponivel: "indisponível",
  desconhecido: "desconhecido",
};

export function rotuloAgente(agente: string): string {
  return ROTULOS_AGENTE[agente] ?? agente;
}

export function rotuloEstado(estado: string): RotuloEstado {
  return ROTULOS_ESTADO[estado] ?? { texto: estado, tom: "info" };
}

export function rotuloCategoria(categoria: string): string {
  return ROTULOS_CATEGORIA[categoria] ?? categoria;
}

/** Aviso exibido na mensagem; `null` quando o atendimento foi concluído. */
export function avisoStatus(status: string): string | null {
  return AVISOS_STATUS[status] ?? null;
}

export function rotuloDisponibilidade(valor: string): string {
  return DISPONIBILIDADE[valor] ?? "desconhecido";
}
