/**
 * Estado da conversa (data-model.md): reducer puro + persistência em sessionStorage.
 */
import type { RespostaEstruturada } from "../api/schemas";
import type { TipoFalha } from "../api/orchestratorClient";

export const CHAVE_SESSAO = "chat-web:v1";
export const VERSAO = 1;
export const LIMITE_MENSAGENS = 200;
export const MAX_NOME = 100;
export const MAX_PERGUNTA = 2000;

export type MensagemUsuario = {
  tipo: "usuario";
  id: string;
  texto: string;
  correlationId: string;
  enviadaEm: string;
  estado: "enviando" | "respondida" | "erro";
};

export type MensagemAtendimento = {
  tipo: "atendimento";
  id: string;
  perguntaId: string;
  resposta: RespostaEstruturada;
  recebidaEm: string;
};

export type MensagemErro = {
  tipo: "erro";
  id: string;
  perguntaId: string;
  falha: TipoFalha;
  campos: string[];
  correlationId: string | null;
};

export type Mensagem = MensagemUsuario | MensagemAtendimento | MensagemErro;

export type ChatState = {
  versao: number;
  nome: string | null;
  mensagens: Mensagem[];
  pendente: string | null;
};

export type Acao =
  | { tipo: "definirNome"; nome: string }
  | { tipo: "trocarNome" }
  | { tipo: "enviar"; id: string; texto: string; correlationId: string; agora: string }
  | {
      tipo: "receberResposta";
      id: string;
      perguntaId: string;
      resposta: RespostaEstruturada;
      agora: string;
    }
  | {
      tipo: "receberErro";
      id: string;
      perguntaId: string;
      falha: TipoFalha;
      campos: string[];
      correlationId: string | null;
    }
  | { tipo: "tentarNovamente"; perguntaId: string; correlationId: string }
  | { tipo: "novaConversa" }
  | { tipo: "restaurar"; estado: ChatState };

export function estadoInicial(): ChatState {
  return { versao: VERSAO, nome: null, mensagens: [], pendente: null };
}

// Caracteres de controle (categoria Cc): bloqueados, exceto \t \n \r na pergunta.
const QUEBRAS = new Set(["\t", "\n", "\r"]);

function temControle(texto: string, permitirQuebras: boolean): boolean {
  for (const ch of texto) {
    const codigo = ch.codePointAt(0) ?? 0;
    const controle = codigo <= 0x1f || (codigo >= 0x7f && codigo <= 0x9f);
    if (controle && !(permitirQuebras && QUEBRAS.has(ch))) return true;
  }
  return false;
}

/** data-model.md ChatState.nome — devolve a mensagem de erro ou `null`. */
export function validarNome(nome: string): string | null {
  const valor = nome.trim();
  if (valor.length < 1 || valor.length > MAX_NOME || temControle(valor, false)) {
    return `Informe um nome com até ${MAX_NOME} caracteres.`;
  }
  return null;
}

/** data-model.md MensagemUsuario.texto — devolve a mensagem de erro ou `null`. */
export function validarPergunta(texto: string): string | null {
  const valor = texto.trim();
  if (valor.length < 1) return "Digite sua pergunta.";
  if (valor.length > MAX_PERGUNTA) return `Limite de ${MAX_PERGUNTA} caracteres excedido.`;
  if (temControle(valor, true)) return "A pergunta contém caracteres inválidos.";
  return null;
}

function limitar(mensagens: Mensagem[]): Mensagem[] {
  return mensagens.length > LIMITE_MENSAGENS ? mensagens.slice(-LIMITE_MENSAGENS) : mensagens;
}

function marcarPergunta(
  mensagens: Mensagem[],
  perguntaId: string,
  mudanca: Partial<MensagemUsuario>,
): Mensagem[] {
  return mensagens.map((m) =>
    m.tipo === "usuario" && m.id === perguntaId ? { ...m, ...mudanca } : m,
  );
}

export function chatReducer(state: ChatState, acao: Acao): ChatState {
  switch (acao.tipo) {
    case "definirNome":
      return validarNome(acao.nome) ? state : { ...state, nome: acao.nome.trim() };

    case "trocarNome":
      return { ...state, nome: null };

    case "enviar": {
      if (!state.nome || state.pendente || validarPergunta(acao.texto)) return state;
      const mensagem: MensagemUsuario = {
        tipo: "usuario",
        id: acao.id,
        texto: acao.texto.trim(),
        correlationId: acao.correlationId,
        enviadaEm: acao.agora,
        estado: "enviando",
      };
      return { ...state, mensagens: limitar([...state.mensagens, mensagem]), pendente: acao.id };
    }

    case "receberResposta": {
      if (state.pendente !== acao.perguntaId) return state;
      const mensagem: MensagemAtendimento = {
        tipo: "atendimento",
        id: acao.id,
        perguntaId: acao.perguntaId,
        resposta: acao.resposta,
        recebidaEm: acao.agora,
      };
      const mensagens = marcarPergunta(state.mensagens, acao.perguntaId, { estado: "respondida" });
      return { ...state, mensagens: limitar([...mensagens, mensagem]), pendente: null };
    }

    case "receberErro": {
      if (state.pendente !== acao.perguntaId) return state;
      const mensagem: MensagemErro = {
        tipo: "erro",
        id: acao.id,
        perguntaId: acao.perguntaId,
        falha: acao.falha,
        campos: acao.campos,
        correlationId: acao.correlationId,
      };
      const mensagens = marcarPergunta(state.mensagens, acao.perguntaId, { estado: "erro" });
      return { ...state, mensagens: limitar([...mensagens, mensagem]), pendente: null };
    }

    case "tentarNovamente": {
      const pergunta = state.mensagens.find(
        (m) => m.tipo === "usuario" && m.id === acao.perguntaId && m.estado === "erro",
      );
      if (state.pendente || !pergunta) return state;
      const semErro = state.mensagens.filter(
        (m) => !(m.tipo === "erro" && m.perguntaId === acao.perguntaId),
      );
      return {
        ...state,
        mensagens: marcarPergunta(semErro, acao.perguntaId, {
          estado: "enviando",
          correlationId: acao.correlationId,
        }),
        pendente: acao.perguntaId,
      };
    }

    case "novaConversa":
      return { ...state, mensagens: [], pendente: null };

    case "restaurar":
      return acao.estado;
  }
}

/** Gera os identificadores de uma nova pergunta (data-model.md MensagemUsuario.correlationId). */
export function novosIds(): { id: string; correlationId: string } {
  return { id: crypto.randomUUID(), correlationId: crypto.randomUUID() };
}

export function salvarEstado(state: ChatState): void {
  try {
    sessionStorage.setItem(CHAVE_SESSAO, JSON.stringify(state));
  } catch {
    // armazenamento indisponível (modo privado/cheio): a conversa segue só em memória
  }
}

/** Restaura a sessão; envios interrompidos pelo recarregamento viram erro `interrompida`. */
export function carregarEstado(): ChatState {
  let bruto: unknown;
  try {
    bruto = JSON.parse(sessionStorage.getItem(CHAVE_SESSAO) ?? "null");
  } catch {
    return estadoInicial();
  }
  if (
    !bruto ||
    typeof bruto !== "object" ||
    (bruto as ChatState).versao !== VERSAO ||
    !Array.isArray((bruto as ChatState).mensagens)
  ) {
    return estadoInicial();
  }
  const salvo = bruto as ChatState;
  const mensagens: Mensagem[] = [];
  for (const m of salvo.mensagens) {
    if (m.tipo === "usuario" && m.estado === "enviando") {
      mensagens.push({ ...m, estado: "erro" });
      mensagens.push({
        tipo: "erro",
        id: `${m.id}-interrompida`,
        perguntaId: m.id,
        falha: "interrompida",
        campos: [],
        correlationId: m.correlationId,
      });
    } else {
      mensagens.push(m);
    }
  }
  return { versao: VERSAO, nome: salvo.nome ?? null, mensagens, pendente: null };
}
