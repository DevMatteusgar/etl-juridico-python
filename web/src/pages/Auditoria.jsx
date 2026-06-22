import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import Layout from "../components/Layout.jsx";
import { Icon } from "../components/icons.jsx";
import { api } from "../lib/api.js";
import { fmtData, mascararNumero } from "../lib/format.js";

const ACOES = {
  processo_registrado: ["Processo registrado", "blue"],
  verificacao_executada: ["Verificação executada", ""],
  sem_mudanca: ["Sem mudança", ""],
  processo_persistido: ["Movimentação registrada", "green"],
  notificacao_enviada: ["Notificação enviada", "green"],
  publicacao_dje_persistida: ["Publicação do DJEN", "blue"],
  quarentena: ["Enviado à revisão", "amber"],
  djen_consultado: ["DJEN consultado", ""],
};

const FILTROS = [
  ["", "Tudo"],
  ["verificacao_executada", "Verificações"],
  ["processo_persistido", "Movimentações"],
  ["quarentena", "Revisões"],
  ["processo_registrado", "Registros"],
];

export default function Auditoria() {
  const navigate = useNavigate();
  const [itens, setItens] = useState([]);
  const [carregando, setCarregando] = useState(true);
  const [acao, setAcao] = useState("");
  const [busca, setBusca] = useState("");

  async function carregar() {
    setCarregando(true);
    try {
      setItens(await api.auditoria({ acao: acao || undefined, entidade_id: busca.trim() || undefined, limite: 200 }));
    } finally {
      setCarregando(false);
    }
  }
  useEffect(() => { carregar(); /* eslint-disable-next-line */ }, [acao]);

  return (
    <Layout titulo="Auditoria do sistema" subtitulo="Registro consultável de verificações e movimentações">
      <div className="filters">
        <div className="field" style={{ flex: "2 1 240px" }}>
          <label>Número do processo</label>
          <div style={{ display: "flex", gap: 8 }}>
            <input className="input mono" placeholder="filtrar por processo" value={busca}
              onChange={(e) => setBusca(e.target.value)} onKeyDown={(e) => e.key === "Enter" && carregar()} />
            <button className="btn ghost sm" onClick={carregar}><Icon.search /></button>
          </div>
        </div>
        <div className="field" style={{ flex: "1 1 320px" }}>
          <label>Tipo de evento</label>
          <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
            {FILTROS.map(([v, l]) => (
              <button key={v} className={`btn ghost sm ${acao === v ? "" : ""}`}
                onClick={() => setAcao(v)}
                style={acao === v ? { background: "var(--ink)", color: "#fff", borderColor: "var(--ink)" } : {}}>
                {l}
              </button>
            ))}
          </div>
        </div>
      </div>

      <div className="card">
        {carregando ? (
          <div className="empty"><span className="spinner dark" style={{ margin: "0 auto" }} /></div>
        ) : itens.length === 0 ? (
          <div className="empty"><div className="big">Nenhum registro</div><div>As ações do sistema aparecem aqui conforme acontecem.</div></div>
        ) : (
          <table className="table">
            <thead><tr><th>Quando</th><th>Evento</th><th>Processo</th><th>Detalhe</th></tr></thead>
            <tbody>
              {itens.map((a, i) => {
                const [label, cor] = ACOES[a.acao] || [a.acao, ""];
                const det = a.detalhe || {};
                let detTxt = "—";
                if ("movimentos_inseridos" in det) detTxt = `${det.movimentos_inseridos} movimento(s)`;
                else if ("encontrado" in det) detTxt = det.encontrado ? "encontrado" : "não encontrado";
                else if (det.motivo) detTxt = det.motivo;
                else if (det.alias) detTxt = det.alias;
                return (
                  <tr key={i} className={a.entidade_id ? "clickable" : ""}
                    onClick={() => a.entidade_id && navigate(`/processos/${a.entidade_id}`)}>
                    <td className="mono muted" style={{ whiteSpace: "nowrap" }}>{fmtData(a.ts, true)}</td>
                    <td><span className={`tag ${cor}`}>{label}</span></td>
                    <td className="mono">{a.entidade_id ? mascararNumero(a.entidade_id) : "—"}</td>
                    <td className="muted">{detTxt}</td>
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
