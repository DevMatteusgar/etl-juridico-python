import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import Layout from "../components/Layout.jsx";
import { Icon } from "../components/icons.jsx";
import { api } from "../lib/api.js";
import { fmtData, mascararNumero, tribunalNome } from "../lib/format.js";

export default function Processos() {
  const navigate = useNavigate();
  const [todos, setTodos] = useState([]);
  const [carregando, setCarregando] = useState(true);
  const [erro, setErro] = useState(null);

  // filtros (aplicados no cliente para data; servidor para número/tribunal)
  const [q, setQ] = useState("");
  const [tribunal, setTribunal] = useState("");
  const [addDe, setAddDe] = useState("");
  const [inicioDe, setInicioDe] = useState("");

  async function carregar() {
    setCarregando(true);
    setErro(null);
    try {
      setTodos(await api.listarProcessos());
    } catch (err) {
      setErro(err.message);
    } finally {
      setCarregando(false);
    }
  }
  useEffect(() => { carregar(); }, []);

  const tribunais = useMemo(
    () => [...new Set(todos.map((p) => p.tribunal_alias))].sort(),
    [todos]
  );

  const filtrados = useMemo(() => {
    return todos.filter((p) => {
      if (q && !p.numero_cnj.replace(/\D/g, "").includes(q.replace(/\D/g, ""))) return false;
      if (tribunal && p.tribunal_alias !== tribunal) return false;
      if (addDe && (!p.criado_em || new Date(p.criado_em) < new Date(addDe))) return false;
      if (inicioDe && (!p.data_ajuizamento || new Date(p.data_ajuizamento) < new Date(inicioDe))) return false;
      return true;
    });
  }, [todos, q, tribunal, addDe, inicioDe]);

  const limpar = () => { setQ(""); setTribunal(""); setAddDe(""); setInicioDe(""); };

  return (
    <Layout titulo="Processos monitorados" subtitulo={`${todos.length} em acompanhamento`}>
      <div className="filters">
        <div className="field" style={{ flex: "2 1 220px" }}>
          <label>Número do processo</label>
          <input className="input mono" placeholder="busca parcial" value={q} onChange={(e) => setQ(e.target.value)} />
        </div>
        <div className="field">
          <label>Tribunal</label>
          <select className="input" value={tribunal} onChange={(e) => setTribunal(e.target.value)}>
            <option value="">Todos</option>
            {tribunais.map((t) => <option key={t} value={t}>{tribunalNome(t)}</option>)}
          </select>
        </div>
        <div className="field">
          <label>Adicionado a partir de</label>
          <input className="input" type="date" value={addDe} onChange={(e) => setAddDe(e.target.value)} />
        </div>
        <div className="field">
          <label>Ajuizado a partir de</label>
          <input className="input" type="date" value={inicioDe} onChange={(e) => setInicioDe(e.target.value)} />
        </div>
        <button className="btn ghost sm" onClick={limpar}>Limpar</button>
        <button className="btn ghost sm" onClick={carregar}><Icon.refresh /> Atualizar</button>
      </div>

      <div className="card">
        {carregando ? (
          <div className="empty"><span className="spinner dark" style={{ margin: "0 auto" }} /></div>
        ) : erro ? (
          <div className="empty"><div className="big">Não foi possível carregar</div><div>{erro}</div></div>
        ) : filtrados.length === 0 ? (
          <div className="empty">
            <div className="big">{todos.length ? "Nenhum processo nesse filtro" : "Nenhum processo monitorado"}</div>
            <div>{todos.length ? "Ajuste os filtros acima." : "Adicione o primeiro processo na página Início."}</div>
          </div>
        ) : (
          <table className="table">
            <thead>
              <tr>
                <th>Processo</th><th>Tribunal</th><th>Classe</th>
                <th>Ajuizado</th><th>Adicionado</th><th>Última verificação</th><th>Mov.</th>
              </tr>
            </thead>
            <tbody>
              {filtrados.map((p) => (
                <tr key={p.numero_cnj} className="clickable" onClick={() => navigate(`/processos/${p.numero_cnj}`)}>
                  <td className="mono" style={{ fontWeight: 500 }}>
                    {mascararNumero(p.numero_cnj)}
                    {p.needs_review && <span className="tag amber" style={{ marginLeft: 8 }}>revisão</span>}
                    {!p.coletado && <span className="tag" style={{ marginLeft: 8 }}>não coletado</span>}
                  </td>
                  <td>{tribunalNome(p.tribunal_alias)}</td>
                  <td className="muted">{p.classe_nome || "—"}</td>
                  <td>{fmtData(p.data_ajuizamento)}</td>
                  <td>{fmtData(p.criado_em)}</td>
                  <td>
                    {p.last_checked_at ? (
                      <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
                        <span className="dot green" /> {fmtData(p.last_checked_at, true)}
                      </span>
                    ) : <span className="muted">—</span>}
                  </td>
                  <td><strong>{p.total_movimentos}</strong></td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </Layout>
  );
}
