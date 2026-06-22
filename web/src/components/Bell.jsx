import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Icon } from "./icons.jsx";
import { useNotificacoes } from "../lib/notifications.js";
import { fmtRelativo, mascararNumero } from "../lib/format.js";

const ICO = { movimentacao: ["mov", Icon.doc], verificacao: ["ver", Icon.refresh], falha: ["fail", Icon.alert] };

export default function Bell() {
  const { itens, naoVistas, marcarVistas } = useNotificacoes();
  const [aberto, setAberto] = useState(false);
  const ref = useRef(null);
  const navigate = useNavigate();
  const lastSeen = Number(localStorage.getItem("datajud:notif:seenSnapshot") || 0);

  useEffect(() => {
    const fora = (e) => { if (ref.current && !ref.current.contains(e.target)) setAberto(false); };
    document.addEventListener("mousedown", fora);
    return () => document.removeEventListener("mousedown", fora);
  }, []);

  function abrir() {
    const novo = !aberto;
    setAberto(novo);
    if (novo) {
      localStorage.setItem("datajud:notif:seenSnapshot", String(Date.now()));
      marcarVistas();
    }
  }

  // Rótulo do badge: respeita o teto visual de 100.
  const badge = naoVistas > 100 ? "100+" : naoVistas;

  return (
    <div className="bell-wrap" ref={ref}>
      <button className="bell-btn" onClick={abrir} aria-label="Notificações">
        <Icon.bell />
        {naoVistas > 0 && <span className="bell-badge">{badge}</span>}
      </button>
      {aberto && (
        <div className="bell-pop">
          <div className="bell-pop-head">
            <h3>Notificações</h3>
            <span className="muted" style={{ fontSize: 12 }}>{itens.length} recentes</span>
          </div>
          <div className="bell-list">
            {itens.length === 0 && (
              <div className="empty" style={{ padding: "34px 20px" }}>
                <div className="big">Tudo em dia</div>
                <div>Movimentações e verificações aparecem aqui.</div>
              </div>
            )}
            {itens.map((n, i) => {
              const [cls, Ico] = ICO[n.tipo] || ICO.verificacao;
              const unseen = new Date(n.ts).getTime() > lastSeen;
              return (
                <div
                  key={i}
                  className={`notif ${unseen ? "unseen" : ""}`}
                  style={{ cursor: n.numero_cnj ? "pointer" : "default" }}
                  onClick={() => { if (n.numero_cnj) { setAberto(false); navigate(`/processos/${n.numero_cnj}`); } }}
                >
                  <div className={`notif-ico ${cls}`}><Ico width={15} height={15} /></div>
                  <div style={{ minWidth: 0 }}>
                    <div className="notif-tit">{n.titulo}</div>
                    {n.numero_cnj && <div className="notif-num">{mascararNumero(n.numero_cnj)}</div>}
                    {n.detalhe && <div className="notif-meta">{n.detalhe}</div>}
                    <div className="notif-meta">{fmtRelativo(n.ts)}</div>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
