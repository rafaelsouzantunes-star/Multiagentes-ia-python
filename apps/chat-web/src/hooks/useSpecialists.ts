import { useCallback, useEffect, useRef, useState } from "react";

import { listarEspecialistas } from "../api/orchestratorClient";
import type { Especialista } from "../api/schemas";

export const INTERVALO_DISPONIBILIDADE_MS = 60_000;

export type Disponibilidade =
  | { estado: "carregando" }
  | { estado: "ok"; especialistas: Especialista[] }
  | { estado: "desconhecido" };

/** Disponibilidade dos especialistas (FR-021): polling de 60 s + atualização manual. */
export function useSpecialists() {
  const [disponibilidade, setDisponibilidade] = useState<Disponibilidade>({ estado: "carregando" });
  const ativo = useRef(true);

  const atualizar = useCallback(async () => {
    try {
      const especialistas = await listarEspecialistas();
      if (ativo.current) setDisponibilidade({ estado: "ok", especialistas });
    } catch {
      if (ativo.current) setDisponibilidade({ estado: "desconhecido" });
    }
  }, []);

  useEffect(() => {
    ativo.current = true;
    // Primeira consulta logo após montar; depois a cada 60 s.
    const inicial = setTimeout(() => void atualizar(), 0);
    const timer = setInterval(() => void atualizar(), INTERVALO_DISPONIBILIDADE_MS);
    return () => {
      ativo.current = false;
      clearTimeout(inicial);
      clearInterval(timer);
    };
  }, [atualizar]);

  return { disponibilidade, atualizar };
}
