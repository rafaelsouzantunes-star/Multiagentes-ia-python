import type { RespostaEstruturada } from "../api/schemas";
import { rotuloAgente, rotuloCategoria, rotuloEstado, type Tom } from "../domain/agents";
import { quemRespondeu } from "../domain/responder";

const ICONES: Record<Tom, string> = { sucesso: "✓", alerta: "⦸", erro: "✕", info: "●" };

function juntar(nomes: string[]): string {
  if (nomes.length <= 1) return nomes.join("");
  return `${nomes.slice(0, -1).join(", ")} e ${nomes.at(-1)}`;
}

/** "Respondido por", assunto e estado de cada especialista consultado (FR-007–FR-009). */
export function AgentBadges({ resposta }: { resposta: RespostaEstruturada }) {
  const { respondentes, consultados } = quemRespondeu(resposta);
  return (
    <>
      <p className="respondido">Respondido por: {juntar(respondentes.map(rotuloAgente))}</p>
      <ul className="selos" aria-label="Agentes e assunto">
        <li className="selo selo--assunto">Assunto: {rotuloCategoria(resposta.categoria)}</li>
        {consultados.map((agente) => {
          const estado = rotuloEstado(agente.estado);
          return (
            <li
              key={`${agente.agente}-${agente.task_id ?? ""}`}
              className={`selo selo--${estado.tom}`}
            >
              <span aria-hidden="true">{ICONES[estado.tom]}</span> {rotuloAgente(agente.agente)}:{" "}
              {estado.texto}
            </li>
          );
        })}
      </ul>
    </>
  );
}
