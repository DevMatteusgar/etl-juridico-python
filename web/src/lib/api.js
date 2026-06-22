// Cliente HTTP da API. Usa caminho relativo /api (nginx em produção, proxy do
// Vite em desenvolvimento), evitando CORS.
const BASE = "/api";

async function req(path, options = {}) {
  const res = await fetch(BASE + path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    let detail = `Erro ${res.status}`;
    try {
      const body = await res.json();
      if (body.detail) detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch (_) {}
    const err = new Error(detail);
    err.status = res.status;
    throw err;
  }
  if (res.status === 204) return null;
  return res.json();
}

export const api = {
  health: () => req("/health"),
  resumo: () => req("/resumo"),
  registrarProcesso: (body) => req("/processos", { method: "POST", body: JSON.stringify(body) }),
  listarProcessos: (params = {}) => {
    const qs = new URLSearchParams();
    if (params.q) qs.set("q", params.q);
    if (params.tribunal) qs.set("tribunal", params.tribunal);
    if (params.ativo !== undefined && params.ativo !== null) qs.set("ativo", params.ativo);
    const s = qs.toString();
    return req("/processos" + (s ? `?${s}` : ""));
  },
  obterProcesso: (numero) => req(`/processos/${encodeURIComponent(numero)}`),
  verificar: (numero) => req(`/processos/${encodeURIComponent(numero)}/verificar`, { method: "POST" }),
  notificacoes: (limite = 100) => req(`/notificacoes?limite=${limite}`),
  auditoria: (params = {}) => {
    const qs = new URLSearchParams();
    if (params.acao) qs.set("acao", params.acao);
    if (params.entidade_id) qs.set("entidade_id", params.entidade_id);
    if (params.correlation_id) qs.set("correlation_id", params.correlation_id);
    qs.set("limite", params.limite || 150);
    return req(`/auditoria?${qs.toString()}`);
  },
  dlq: (status) => req("/dlq" + (status ? `?status=${status}` : "")),
};
