import type { RespostaEstruturada } from "../api/schemas";
import { rotuloAgente, rotuloEstado } from "../domain/agents";

const segundos = new Intl.NumberFormat("pt-BR", {
  maximumFractionDigits: 1,
  minimumFractionDigits: 1,
});
const dataHora = new Intl.DateTimeFormat("pt-BR", { dateStyle: "short", timeStyle: "medium" });

function horario(iso: string): string {
  const data = new Date(iso);
  return Number.isNaN(data.getTime()) ? iso : dataHora.format(data);
}

/** "Detalhes do atendimento" sob demanda (FR-011, FR-005). */
export function ResponseDetails({ resposta }: { resposta: RespostaEstruturada }) {
  return (
    <details className="detalhes">
      <summary>Detalhes do atendimento</summary>
      <dl>
        {resposta.agentes.map((agente) => {
          const partes = [
            rotuloEstado(agente.estado).texto,
            `${segundos.format(agente.duracao_ms / 1000)} s`,
            ...(agente.skill_id ? [`habilidade ${agente.skill_id}`] : []),
          ];
          return (
            <div key={`${agente.agente}-${agente.task_id ?? ""}`} className="contents">
              <dt>{rotuloAgente(agente.agente)}</dt>
              <dd>{partes.join(" · ")}</dd>
            </div>
          );
        })}
        <dt>Atendimento</dt>
        <dd>{resposta.atendimento_id}</dd>
        <dt>Correlação</dt>
        <dd data-testid="correlation-id">{resposta.correlation_id}</dd>
        <dt>Respondido em</dt>
        <dd>{horario(resposta.respondido_em)}</dd>
      </dl>
    </details>
  );
}
