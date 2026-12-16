/**
 * Cliente da API do Orquestrador (contracts/orchestrator-consumption.md).
 * Sempre usa caminhos relativos `/api/...`: o proxy (nginx/Vite) encaminha ao Orquestrador.
 */
import {
  ListaEspecialistasSchema,
  ProblemDetailsSchema,
  RespostaEstruturadaSchema,
  type Especialista,
  type RespostaEstruturada,
} from "./schemas";

export const API_BASE = "/api";
export const TEMPO_LIMITE_MS = 60_000;

/** Tipos de falha exibidos na conversa (data-model.md, MensagemErro.falha). */
export type TipoFalha =
  | "validacao"
  | "nao_autorizado"
  | "limite"
  | "indisponivel"
  | "erro_interno"
  | "tempo_esgotado"
  | "rede"
  | "resposta_invalida"
  | "interrompida";

export class FalhaAtendimento extends Error {
  readonly tipo: TipoFalha;
  readonly campos: string[];
  readonly correlationId: string | null;

  constructor(tipo: TipoFalha, campos: string[] = [], correlationId: string | null = null) {
    super(`falha no atendimento: ${tipo}`);
    this.name = "FalhaAtendimento";
    this.tipo = tipo;
    this.campos = campos;
    this.correlationId = correlationId;
  }
}

function url(caminho: string): string {
  return new URL(`${API_BASE}${caminho}`, window.location.href).toString();
}

function tipoPorStatus(status: number): TipoFalha {
  if (status === 401 || status === 403) return "nao_autorizado";
  if (status === 422) return "validacao";
  if (status === 429) return "limite";
  if (status === 502 || status === 503 || status === 504) return "indisponivel";
  return "erro_interno";
}

async function falhaHttp(resposta: Response): Promise<FalhaAtendimento> {
  let campos: string[] = [];
  let correlationId = resposta.headers.get("X-Correlation-ID");
  try {
    const problema = ProblemDetailsSchema.safeParse(await resposta.json());
    if (problema.success) {
      campos = [...new Set((problema.data.errors ?? []).map((e) => e.campo))];
      correlationId = problema.data.correlation_id ?? correlationId;
    }
  } catch {
    // corpo não-JSON (ex.: página de erro do proxy)
  }
  return new FalhaAtendimento(tipoPorStatus(resposta.status), campos, correlationId);
}

type EnvioPergunta = {
  nome: string;
  pergunta: string;
  correlationId: string;
  tempoLimiteMs?: number;
};

/** Envia a pergunta e devolve a resposta validada; lança `FalhaAtendimento` em qualquer falha. */
export async function enviarPergunta({
  nome,
  pergunta,
  correlationId,
  tempoLimiteMs = TEMPO_LIMITE_MS,
}: EnvioPergunta): Promise<RespostaEstruturada> {
  const controle = new AbortController();
  const timer = setTimeout(() => controle.abort(), tempoLimiteMs);
  let resposta: Response;
  try {
    resposta = await fetch(url("/v1/atendimentos"), {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Correlation-ID": correlationId },
      body: JSON.stringify({ nome, pergunta }),
      signal: controle.signal,
    });
  } catch {
    throw new FalhaAtendimento(
      controle.signal.aborted ? "tempo_esgotado" : "rede",
      [],
      correlationId,
    );
  } finally {
    clearTimeout(timer);
  }

  if (!resposta.ok) throw await falhaHttp(resposta);

  let corpo: unknown;
  try {
    corpo = await resposta.json();
  } catch {
    throw new FalhaAtendimento("resposta_invalida", [], correlationId);
  }
  const validado = RespostaEstruturadaSchema.safeParse(corpo);
  if (!validado.success) throw new FalhaAtendimento("resposta_invalida", [], correlationId);
  return validado.data;
}

/** Especialistas descobertos pelo Orquestrador (US5). */
export async function listarEspecialistas(): Promise<Especialista[]> {
  let resposta: Response;
  try {
    resposta = await fetch(url("/v1/especialistas"), { headers: { Accept: "application/json" } });
  } catch {
    throw new FalhaAtendimento("rede");
  }
  if (!resposta.ok) throw await falhaHttp(resposta);
  const validado = ListaEspecialistasSchema.safeParse(await resposta.json().catch(() => null));
  if (!validado.success) throw new FalhaAtendimento("resposta_invalida");
  return validado.data;
}
