import { useEffect, useState } from "react";
import { fmtData, mascararTextoPublicacao } from "../lib/format.js";
import { Icon } from "./icons.jsx";

// Monta a linha do tempo (assinatura visual): movimentos do Datajud em ordem
// cronológica decrescente, com as publicações do DJEN correlacionadas anexadas
// ao seu movimento, e as não correlacionadas como nós próprios.
//
// Cada publicação do DJEN traz um botão "Ler publicação completa", que abre um
// modal sobreposto com o teor integral e um botão de fechar.
export default function Timeline({ movimentos = [], publicacoes = [] }) {
  const [aberta, setAberta] = useState(null); // publicação aberta no modal

  // Fecha o modal com a tecla Esc.
  useEffect(() => {
    if (!aberta) return;
    const onKey = (e) => e.key === "Escape" && setAberta(null);
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [aberta]);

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

  const trecho = (teor) => {
    const t = mascararTextoPublicacao(teor);
    return t.length > 220 ? t.slice(0, 220) + "…" : t;
  };

  // Botão padrão para abrir a publicação completa.
  const botaoLer = (p) =>
    p.teor ? (
      <button className="pub-expand" onClick={() => setAberta(p)}>
        <Icon.doc width={13} height={13} /> Ler publicação completa
      </button>
    ) : null;

  return (
    <>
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
                  {p.teor && <div style={{ marginTop: 4 }}>{trecho(p.teor)}</div>}
                  {botaoLer(p)}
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
              {e.pub.teor && <div className="tl-body">{trecho(e.pub.teor)}</div>}
              {botaoLer(e.pub)}
            </div>
          )
        )}
      </div>

      {aberta && (
        <div className="modal-overlay" onClick={() => setAberta(null)}>
          <div className="modal" role="dialog" aria-modal="true" onClick={(ev) => ev.stopPropagation()}>
            <div className="modal-head">
              <div>
                <div className="modal-eyebrow">DJEN · {aberta.tipo || "Publicação"}</div>
                <h3>Publicação completa</h3>
              </div>
              <button className="modal-close" onClick={() => setAberta(null)} aria-label="Fechar">
                <Icon.x width={18} height={18} />
              </button>
            </div>
            <div className="modal-meta">
              {aberta.tribunal && <span><strong>Tribunal:</strong> {aberta.tribunal}</span>}
              {aberta.orgao && <span><strong>Órgão:</strong> {aberta.orgao}</span>}
              <span><strong>Disponibilização:</strong> {fmtData(aberta.data_disponibilizacao)}</span>
              {aberta.data_publicacao && <span><strong>Publicação:</strong> {fmtData(aberta.data_publicacao)}</span>}
            </div>
            <div className="modal-body">{mascararTextoPublicacao(aberta.teor)}</div>
            <div className="modal-foot">
              <button className="btn ghost" onClick={() => setAberta(null)}>Fechar</button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
