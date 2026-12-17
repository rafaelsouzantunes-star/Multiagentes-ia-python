import { rotuloAgente, rotuloDisponibilidade } from "../domain/agents";
import { useSpecialists } from "../hooks/useSpecialists";

/** Disponibilidade dos especialistas no cabeçalho (US5). Falhas nunca afetam o chat. */
export function SpecialistStatus() {
  const { disponibilidade, atualizar } = useSpecialists();

  return (
    <section className="especialistas" aria-label="Disponibilidade dos especialistas">
      <span>Especialistas:</span>
      {disponibilidade.estado === "carregando" && <span>verificando…</span>}
      {disponibilidade.estado === "desconhecido" && (
        <span>Disponibilidade dos especialistas: desconhecida</span>
      )}
      {disponibilidade.estado === "ok" && (
        <ul>
          {disponibilidade.especialistas.map((e) => {
            const nome = rotuloAgente(e.nome ?? e.base_url);
            const situacao = rotuloDisponibilidade(e.disponibilidade);
            return (
              <li key={e.base_url}>
                <span className={`ponto ponto--${e.disponibilidade}`} aria-hidden="true" />
                {`${nome}: ${situacao}`}
              </li>
            );
          })}
        </ul>
      )}
      <button type="button" className="botao--link" onClick={() => void atualizar()}>
        Atualizar disponibilidade
      </button>
    </section>
  );
}
