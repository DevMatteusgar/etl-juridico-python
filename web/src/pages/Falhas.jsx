import { useEffect, useState } from "react";
import Layout from "../components/Layout.jsx";
import { Icon } from "../components/icons.jsx";
import { api } from "../lib/api.js";
import { fmtData } from "../lib/format.js";

const STATUS = {
  pendente: ["Pendente · retry", "amber"],
  resolvido: ["Resolvido", "green"],
  morto: ["Morto · revisar", "red"],
};
const FILTROS = [["", "Todas"], ["pendente", "Pendentes"], ["morto", "Mortas"], ["resolvido", "Resolvidas"]];

export default function Falhas() {
  const [itens, setItens] = useState([]);
  const [carregando, setCarregando] = useState(true);
  const [status, setStatus] = useState("");

  async function carregar() {
    setCarregando(true);
    try {
      setItens(await api.dlq(status || undefined));
    } finally {
      setCarregando(false);
    }
  }
  useEffect(() => { carregar(); /* eslint-disable-next-line */ }, [status]);

  const contagem = {
    pendente: itens.filter((i) => i.status === "pendente").length,
    morto: itens.filter((i) => i.status === "morto").length,
  };

  return (
    <Layout titulo="Falhas do sistema" subtitulo="Fila de eventos com erro (dead-letter queue) e retentativas">
      <div className="row" style={{ marginBottom: 20 }}>
        <div className="card card-pad" style={{ flex: 1 }}>
          <div className="eyebrow">Aguardando retry</div>
          <div style={{ fontFamily: "var(--serif)", fontSize: 30, fontWeight: 700, color: "var(--amber)" }}>{contagem.pendente}</div>
          <div className="muted" style={{ fontSize: 12.5 }}>reprocessadas automaticamente com backoff</div>
        </div>
        <div className="card card-pad" style={{ flex: 1 }}>
          <div className="eyebrow">Exigem atenção</div>
          <div style={{ fontFamily: "var(--serif)", fontSize: 30, fontWeight: 700, color: "var(--red)" }}>{contagem.morto}</div>
          <div className="muted" style={{ fontSize: 12.5 }}>esgotaram as tentativas — inspeção manual</div>
        </div>
      </div>

      <div className="filters">
        <div className="field">
          <label>Status</label>
          <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
            {FILTROS.map(([v, l]) => (
              <button key={v} className="btn ghost sm" onClick={() => setStatus(v)}
                style={status === v ? { background: "var(--ink)", color: "#fff", borderColor: "var(--ink)" } : {}}>{l}</button>
            ))}
          </div>
        </div>
        <button className="btn ghost sm" onClick={carregar} style={{ marginLeft: "auto" }}><Icon.refresh /> Atualizar</button>
      </div>

      <div className="card">
        {carregando ? (
          <div className="empty"><span className="spinner dark" style={{ margin: "0 auto" }} /></div>
        ) : itens.length === 0 ? (
          <div className="empty">
            <div className="big">Nenhuma falha registrada</div>
            <div>Quando um evento não puder ser processado, ele aparece aqui para acompanhamento.</div>
          </div>
        ) : (
          <table className="table">
            <thead><tr><th>Status</th><th>Evento</th><th>Tentativas</th><th>Próx. retry</th><th>Erro</th></tr></thead>
            <tbody>
              {itens.map((d) => {
                const [label, cor] = STATUS[d.status] || [d.status, ""];
                return (
                  <tr key={d.id}>
                    <td><span className={`tag ${cor}`}>{label}</span></td>
                    <td className="mono">{d.tipo_evento}</td>
                    <td><strong>{d.tentativas}</strong></td>
                    <td className="muted mono">{d.proxima_tentativa ? fmtData(d.proxima_tentativa, true) : "—"}</td>
                    <td className="muted" style={{ maxWidth: 360, fontSize: 12.5 }}>{d.erro || "—"}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </div>
    </Layout>
  );
}
