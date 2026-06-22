import { fmtData } from "../lib/format.js";

// Monta a linha do tempo (assinatura visual): movimentos do Datajud em ordem
// cronológica decrescente, com as publicações do DJEN correlacionadas anexadas
// ao seu movimento, e as não correlacionadas como nós próprios.
export default function Timeline({ movimentos = [], publicacoes = [] }) {
  const porMovimento = new Map();
  const soltas = [];
  for (const p of publicacoes) {
    if (p.movimento_id) {
      const arr = porMovimento.get(p.movimento_id) || [];
      arr.push(p);
      porMovimento.set(p.movimento_id, arr);
    } else {
      soltas.push(p);
    }
  }

  const entradas = [
    ...movimentos.map((m) => ({ tipo: "mov", data: m.data_hora, mov: m })),
    ...soltas.map((p) => ({ tipo: "dje", data: p.data_disponibilizacao || p.data_publicacao, pub: p })),
  ].sort((a, b) => new Date(b.data) - new Date(a.data));

  if (entradas.length === 0) {
    return <div className="muted" style={{ fontSize: 13.5 }}>Nenhuma movimentação registrada ainda.</div>;
  }

  return (
    <div className="timeline">
      {entradas.map((e, i) =>
        e.tipo === "mov" ? (
          <div className="tl-item" key={i}>
            <div className="tl-date">{fmtData(e.mov.data_hora, true)}</div>
            <div className="tl-title">
              <span className="tag tpu">{e.mov.codigo_tpu}</span>
              <span>{e.mov.nome || "Movimento"}</span>
            </div>
            {(porMovimento.get(e.mov.id) || []).map((p, j) => (
              <div className="tl-pub" key={j}>
                <span className="lab">DJEN · {p.tipo || "Publicação"}</span>
                {p.tribunal ? ` · ${p.tribunal}` : ""}
                <div>Disponibilizado em {fmtData(p.data_disponibilizacao)}</div>
                {p.teor && <div style={{ marginTop: 4 }}>{p.teor.slice(0, 220)}{p.teor.length > 220 ? "…" : ""}</div>}
              </div>
            ))}
          </div>
        ) : (
          <div className="tl-item dje" key={i}>
            <div className="tl-date">{fmtData(e.pub.data_disponibilizacao)}</div>
            <div className="tl-title">
              <span className="tag blue">DJEN</span>
              <span>{e.pub.tipo || "Publicação no diário"}</span>
            </div>
            {e.pub.teor && <div className="tl-body">{e.pub.teor.slice(0, 220)}{e.pub.teor.length > 220 ? "…" : ""}</div>}
          </div>
        )
      )}
    </div>
  );
}
