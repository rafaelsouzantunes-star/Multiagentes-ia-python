/**
 * Schemas (zod) das respostas do Orquestrador — espelham orchestrator.openapi.yaml (feature 001).
 * Enumerações são aceitas como texto livre para tolerar valores novos (FR-012, research.md R4).
 */
import { z } from "zod";

export const AgenteConsultadoSchema = z.object({
  agente: z.string().min(1),
  skill_id: z.string().nullish(),
  task_id: z.string().nullish(),
  estado: z.string().min(1),
  duracao_ms: z.number().int().nonnegative(),
});

export const RespostaEstruturadaSchema = z.object({
  atendimento_id: z.string().min(1),
  correlation_id: z.string().min(1),
  nome: z.string(),
  pergunta: z.string(),
  categoria: z.string().min(1),
  resposta: z.string().min(1),
  agentes: z.array(AgenteConsultadoSchema).min(1),
  status: z.string().min(1),
  proximos_passos: z.array(z.string()),
  respondido_em: z.string().min(1),
});

export const ProblemDetailsSchema = z.object({
  type: z.string(),
  title: z.string(),
  status: z.number().int(),
  detail: z.string(),
  instance: z.string().optional(),
  // Obrigatório no contrato, mas tolerado ausente (ex.: erro gerado pelo proxy).
  correlation_id: z.string().optional(),
  errors: z.array(z.object({ campo: z.string(), mensagem: z.string() })).optional(),
});

export const EspecialistaRegistradoSchema = z.object({
  nome: z.string().nullable(),
  base_url: z.string(),
  versao: z.string().nullish(),
  disponibilidade: z.string(),
  skills: z.array(z.string()).default([]),
  ultima_verificacao: z.string().nullish(),
});

export const ListaEspecialistasSchema = z.array(EspecialistaRegistradoSchema);

export type AgenteConsultado = z.infer<typeof AgenteConsultadoSchema>;
export type RespostaEstruturada = z.infer<typeof RespostaEstruturadaSchema>;
export type ProblemDetails = z.infer<typeof ProblemDetailsSchema>;
export type EspecialistaRegistrado = z.input<typeof EspecialistaRegistradoSchema>;
export type Especialista = z.infer<typeof EspecialistaRegistradoSchema>;
