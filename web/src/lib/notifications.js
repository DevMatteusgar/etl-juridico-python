import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "./api.js";

const SEEN_KEY = "datajud:notif:lastSeen";

// Busca o feed periodicamente e calcula quantas notificações são mais recentes
// que a última vez que o usuário abriu o sininho (persistido em localStorage).
export function useNotificacoes(intervaloMs = 30000) {
  const [itens, setItens] = useState([]);
  const [naoVistas, setNaoVistas] = useState(0);
  const lastSeenRef = useRef(localStorage.getItem(SEEN_KEY) || "1970-01-01T00:00:00Z");

  const recalcular = useCallback((lista) => {
    const ls = new Date(lastSeenRef.current).getTime();
    setNaoVistas(lista.filter((n) => new Date(n.ts).getTime() > ls).length);
  }, []);

  const carregar = useCallback(async () => {
    try {
      const lista = await api.notificacoes(100);
      setItens(lista);
      recalcular(lista);
    } catch (_) {
      /* silencioso: o sininho não deve quebrar a navegação */
    }
  }, [recalcular]);

  useEffect(() => {
    carregar();
    const t = setInterval(carregar, intervaloMs);
    return () => clearInterval(t);
  }, [carregar, intervaloMs]);

  const marcarVistas = useCallback(() => {
    const agora = new Date().toISOString();
    lastSeenRef.current = agora;
    localStorage.setItem(SEEN_KEY, agora);
    setNaoVistas(0);
  }, []);

  return { itens, naoVistas, marcarVistas, recarregar: carregar };
}
