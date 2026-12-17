/** Indicador de atendimento em andamento (FR-020). */
export function TypingIndicator({ demorando }: { demorando: boolean }) {
  return (
    <div className="msg msg--digitando">
      Preparando resposta…
      {demorando && (
        <span className="digitando__extra">
          Consultas a especialistas podem levar um pouco mais.
        </span>
      )}
    </div>
  );
}
