import type { TipoFalha } from "../api/orchestratorClient";
import type { MensagemErro } from "../domain/chatReducer";

/** Textos contratuais (contracts/ui-behavior.md, "Mensagens de erro"). */
export const TEXTOS_FALHA: Record<TipoFalha, string> = {
  validacao: "Não foi possível enviar: verifique a pergunta.",
  nao_autorizado: "Acesso ao atendimento não autorizado. Avise o administrador.",
  limite: "Muitas perguntas em sequência. Aguarde alguns segundos e tente de novo.",
  indisponivel: "O atendimento está temporariamente indisponível. Tente novamente em instantes.",
  erro_interno: "Ocorreu um erro inesperado no atendimento.",
  tempo_esgotado: "O atendimento demorou mais que o esperado.",
  rede: "Sem conexão com o atendimento. Verifique sua internet.",
  resposta_invalida: "Recebemos uma resposta inesperada do atendimento.",
  interrompida: "O envio foi interrompido.",
};

const CAMPOS: Record<string, string> = { nome: "o nome", pergunta: "a pergunta" };

/** data-model.md MensagemErro.falha e MensagemErro.campos → texto exibido. */
export function textoFalha(mensagem: Pick<MensagemErro, "falha" | "campos">): string {
  if (mensagem.falha === "validacao") {
    const campos = mensagem.campos.map((c) => CAMPOS[c]).filter(Boolean);
    const alvo = campos.length > 0 ? campos.join(" e ") : "a pergunta";
    return `Não foi possível enviar: verifique ${alvo}.`;
  }
  return TEXTOS_FALHA[mensagem.falha];
}

type Props = {
  mensagem: MensagemErro;
  podeTentar: boolean;
  onTentarNovamente: () => void;
};

/** Erro amigável na conversa com "Tentar novamente" (FR-014–FR-016). */
export function ErrorMessage({ mensagem, podeTentar, onTentarNovamente }: Props) {
  const permiteReenvio = mensagem.falha !== "validacao";
  return (
    <article className="msg msg--erro" aria-label="Erro no atendimento">
      <p>{textoFalha(mensagem)}</p>
      {permiteReenvio && (
        <button type="button" className="botao" disabled={!podeTentar} onClick={onTentarNovamente}>
          Tentar novamente
        </button>
      )}
    </article>
  );
}
