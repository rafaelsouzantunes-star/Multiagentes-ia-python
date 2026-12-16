/**
 * T009 — contrato: os schemas e rótulos da SPA acompanham o OpenAPI do Orquestrador (001).
 */
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

import { describe, expect, it } from "vitest";
import { parse } from "yaml";

import {
  EspecialistaRegistradoSchema,
  ProblemDetailsSchema,
  RespostaEstruturadaSchema,
} from "../../src/api/schemas";
import { ROTULOS_CATEGORIA, ROTULOS_ESTADO, ROTULOS_STATUS } from "../../src/domain/agents";

type Schema = { required?: string[]; enum?: string[]; example?: unknown };

// Os testes rodam a partir de apps/chat-web (npm test / make test).
const CONTRACT = resolve(
  process.cwd(),
  "../../specs/001-multiagent-support-a2a/contracts/orchestrator.openapi.yaml",
);
const spec = parse(readFileSync(CONTRACT, "utf-8")) as {
  components: { schemas: Record<string, Schema> };
};
const schemas = spec.components.schemas;

function schema(nome: string): Schema {
  const s = schemas[nome];
  if (!s) throw new Error(`schema ${nome} ausente no contrato`);
  return s;
}

describe("contrato do Orquestrador", () => {
  it("o exemplo de RespostaEstruturada é aceito pelo schema da SPA", () => {
    const exemplo = schema("RespostaEstruturada").example;
    expect(RespostaEstruturadaSchema.safeParse(exemplo).success).toBe(true);
  });

  it.each([
    ["RespostaEstruturada", RespostaEstruturadaSchema.shape],
    ["ProblemDetails", ProblemDetailsSchema.shape],
    ["EspecialistaRegistrado", EspecialistaRegistradoSchema.shape],
  ])("campos obrigatórios de %s existem no schema da SPA", (nome, shape) => {
    for (const campo of schema(nome).required ?? []) {
      expect(Object.keys(shape)).toContain(campo);
    }
  });

  it.each([
    ["Categoria", ROTULOS_CATEGORIA],
    ["StatusAtendimento", ROTULOS_STATUS],
    ["EstadoAgente", ROTULOS_ESTADO],
  ])("todo valor do enum %s tem rótulo na interface", (nome, rotulos) => {
    const valores = schema(nome).enum ?? [];
    expect(valores.length).toBeGreaterThan(0);
    for (const valor of valores) {
      expect(Object.keys(rotulos)).toContain(valor);
    }
  });
});
