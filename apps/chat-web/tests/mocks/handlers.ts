/**
 * Simulação do Orquestrador (MSW) — mesmos formatos de orchestrator.openapi.yaml (feature 001).
 */
import { HttpResponse, delay, http, type HttpResponseResolver } from "msw";

import type { EspecialistaRegistrado, RespostaEstruturada } from "../../src/api/schemas";

export const ATENDIMENTOS = "*/api/v1/atendimentos";
export const ESPECIALISTAS = "*/api/v1/especialistas";

type Corpo = { nome: string; pergunta: string };

export function respostaBase(over: Partial<RespostaEstruturada> = {}): RespostaEstruturada {
  return {
    atendimento_id: "6f1c1b0e-2b7a-4d2f-9a51-2f0c3c9e8a10",
    correlation_id: "0b9c2f5e-8f3d-4a8e-b1a7-7d1e7f6c2a33",
    nome: "Maria",
    pergunta: "Como redefino minha senha do portal?",
    categoria: "suporte_geral",
    resposta: "Olá, Maria! Use a opção **Esqueci minha senha** no portal.",
    agentes: [{ agente: "orquestrador", estado: "DIRETO", duracao_ms: 1450 }],
    status: "concluido",
    proximos_passos: ["Acesse o portal do cliente."],
    respondido_em: "2026-12-14T14:03:22Z",
    ...over,
  };
}

const orq = { agente: "orquestrador", estado: "DIRETO", duracao_ms: 1200 };
const seg = (estado = "COMPLETED") => ({
  agente: "security-agent",
  skill_id: "protecao-dados",
  task_id: "t-sec",
  estado,
  duracao_ms: 6200,
});
const com = (estado = "COMPLETED") => ({
  agente: "commercial-agent",
  skill_id: "planos-precos",
  task_id: "t-com",
  estado,
  duracao_ms: 4100,
});

/** Respostas típicas por cenário (para testes de US2/US3). */
export const cenarios = {
  suporte: () => respostaBase(),
  seguranca: () =>
    respostaBase({
      categoria: "seguranca_informacao",
      resposta: "Olá, Maria! Sim, os dados são criptografados em trânsito e em repouso.",
      agentes: [orq, seg()],
      proximos_passos: ["Consulte a política de segurança."],
    }),
  comercial: () =>
    respostaBase({
      categoria: "comercial",
      resposta: "Olá, Maria! O ERP Nexus tem os planos **Essencial** e **Profissional**.",
      agentes: [orq, com()],
      proximos_passos: ["Agende uma demonstração.", "Solicite uma proposta."],
    }),
  multipla: () =>
    respostaBase({
      categoria: "multipla",
      resposta: "Olá, Maria! O Enterprise é sob consulta e a empresa segue a ISO 27001.",
      agentes: [orq, seg(), com()],
    }),
  recusa: () =>
    respostaBase({
      categoria: "seguranca_informacao",
      resposta: "Olá, Maria! Não posso ajudar a invadir sistemas.",
      agentes: [orq, seg("REJECTED")],
    }),
  foraDominio: () =>
    respostaBase({
      categoria: "suporte_geral",
      resposta: "Olá, Maria! Posso orientar você diretamente.",
      agentes: [orq, seg("REJECTED")],
    }),
  parcial: () =>
    respostaBase({
      categoria: "multipla",
      status: "parcial",
      resposta: "Olá, Maria! Sim, os dados são criptografados.",
      agentes: [orq, seg(), com("INDISPONIVEL")],
    }),
  falha: () =>
    respostaBase({
      categoria: "seguranca_informacao",
      status: "falha",
      resposta: "Olá, Maria! No momento não consegui consultar a área especializada.",
      agentes: [orq, seg("INDISPONIVEL")],
      proximos_passos: ["Tente novamente em alguns minutos."],
    }),
  desconhecido: () =>
    respostaBase({
      categoria: "juridico",
      status: "concluido",
      agentes: [orq, { agente: "legal-agent", estado: "COMPLETED", duracao_ms: 900 }],
    }),
} satisfies Record<string, () => RespostaEstruturada>;

/** Escolhe a resposta pelo conteúdo da pergunta (como o roteador simulado da 001). */
export function porPergunta(pergunta: string): RespostaEstruturada {
  const q = pergunta.toLowerCase();
  if (q.includes("iso 27001")) return cenarios.multipla();
  if (q.includes("cripto")) return cenarios.seguranca();
  if (q.includes("plano")) return cenarios.comercial();
  return cenarios.suporte();
}

/** Handler de atendimento que ecoa nome, pergunta e correlation id. */
export function atendimento(
  escolher: (corpo: Corpo) => RespostaEstruturada = (c) => porPergunta(c.pergunta),
  opcoes: { atrasoMs?: number } = {},
) {
  const resolver: HttpResponseResolver = async ({ request }) => {
    const corpo = (await request.json()) as Corpo;
    if (opcoes.atrasoMs) await delay(opcoes.atrasoMs);
    const cid = request.headers.get("X-Correlation-ID") ?? "sem-id";
    const base = escolher(corpo);
    return HttpResponse.json(
      { ...base, nome: corpo.nome, pergunta: corpo.pergunta, correlation_id: cid },
      { headers: { "X-Correlation-ID": cid } },
    );
  };
  return http.post(ATENDIMENTOS, resolver);
}

/** ProblemDetails (RFC 9457) como o Orquestrador devolve. */
export function problema(
  status: number,
  extra: Record<string, unknown> = {},
): ReturnType<typeof http.post> {
  return http.post(ATENDIMENTOS, () =>
    HttpResponse.json(
      {
        type: "https://errors.example/teste",
        title: "Erro",
        status,
        detail: "detalhe técnico interno: stacktrace xyz",
        correlation_id: "11111111-2222-4333-8444-555555555555",
        ...extra,
      },
      { status, headers: { "Content-Type": "application/problem+json" } },
    ),
  );
}

export const especialistasPadrao: EspecialistaRegistrado[] = [
  {
    nome: "security-agent",
    base_url: "http://security-agent:8001",
    versao: "1.0.0",
    disponibilidade: "disponivel",
    skills: ["protecao-dados", "controle-acesso"],
    ultima_verificacao: "2026-12-14T14:00:00Z",
  },
  {
    nome: "commercial-agent",
    base_url: "http://commercial-agent:8002",
    versao: "1.0.0",
    disponibilidade: "disponivel",
    skills: ["planos-precos"],
    ultima_verificacao: "2026-12-14T14:00:00Z",
  },
];

export function especialistas(lista: EspecialistaRegistrado[] = especialistasPadrao) {
  return http.get(ESPECIALISTAS, () => HttpResponse.json(lista));
}

export const defaultHandlers = [atendimento(), especialistas()];
