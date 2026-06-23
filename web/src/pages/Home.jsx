import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import Layout from "../components/Layout.jsx";
import Timeline from "../components/Timeline.jsx";
import { Icon } from "../components/icons.jsx";
import { useToast } from "../components/Toast.jsx";
import { api } from "../lib/api.js";
import { fmtRelativo, mascararNumero, tribunalNome } from "../lib/format.js";

export default function Home() {
  const toast = useToast();
  const navigate = useNavigate();

  // --- Painel (visão geral) ---
  const [resumo, setResumo] = useState(null);
  async function carregarResumo() {
    try {
      setResumo(await api.resumo());
    } catch (_) {
      /* o painel não deve quebrar a página */
    }
  }
  useEffect(() => { carregarResumo(); }, []);

  // --- Registro ---
  const [form, setForm] = useState({ numero_cnj: "", oab: "", notificar_email: "", freq_horas: 6 });
  const [registrando, setRegistrando] = useState(false);
  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));

  async function registrar(e) {
    e.preventDefault();
    if (!form.numero_cnj.trim()) return;
    setRegistrando(true);
    try {
      const body = {
        numero_cnj: form.numero_cnj.trim(),
        oab: form.oab.trim() || null,
        notificar_email: form.notificar_email.trim() || null,
        freq_horas: Number(form.freq_horas) || 6,
      };
      const p = await api.registrarProcesso(body);
      toast(`Processo adicionado ao monitoramento.`);
      navigate(`/processos/${p.numero_cnj}`);
    } catch (err) {
      toast(err.message, "err");
    } finally {
      setRegistrando(false);
    }
  }

  // --- Verificação manual ---
  const [numVerif, setNumVerif] = useState("");
  const [verificando, setVerificando] = useState(false);
  const [resultado, setResultado] = useState(null);
  const [proc, setProc] = useState(null);

  async function verificar(e) {
    e.preventDefault();
    const numero = numVerif.trim();
    if (!numero) return;
    setVerificando(true);
    setResultado(null);
    setProc(null);
    try {
      let res;
      try {
        res = await api.verificar(numero);
      } catch (err) {
        // Ainda não monitorado: registra e verifica (a verificação exige monitoramento).
        if (err.status === 404) {
          await api.registrarProcesso({ numero_cnj: numero });
          res = await api.verificar(numero);
          toast("Processo adicionado ao monitoramento.");
        } else {
          throw err;
        }
      }
      setResultado(res);
      // Se encontrou, busca a capa para exibir as movimentações (persistência é assíncrona).
      if (res.encontrado) {
        for (let i = 0; i < 6; i++) {
          await new Promise((r) => setTimeout(r, 1000));
          try {
            const p = await api.obterProcesso(res.numero_cnj);
            setProc(p);
            if (p.movimentos?.length) break;
          } catch (_) { /* ainda não coletado */ }
        }
      }
    } catch (err) {
      toast(err.message, "err");
    } finally {
      setVerificando(false);
      carregarResumo();
    }
  }

  const banner = resultado && (
    <div className={`result-banner ${!resultado.encontrado ? "none" : resultado.em_quarentena ? "warn" : resultado.houve_mudanca ? "ok" : "none"}`}>
      {resultado.houve_mudanca ? <Icon.check /> : resultado.encontrado ? <Icon.refresh /> : <Icon.alert />}
      <div>
        <div className="rb-tit">{resultado.mensagem}</div>
        <div className="rb-sub mono">{mascararNumero(resultado.numero_cnj)}</div>
      </div>
    </div>
  );

  return (
    <Layout titulo="Início" subtitulo="Adicione processos e verifique movimentações na hora">
      {/* Painel: visão geral */}
      <div className="dash">
        <div className="stat-card">
          <div className="stat-eyebrow"><Icon.list className="stat-ico" /> Processos monitorados</div>
          <div className="stat-num">{resumo ? resumo.total_monitorados : "—"}</div>
          <div className="stat-foot">em acompanhamento automático</div>
        </div>
        <div className="stat-card alt">
          <div className="stat-eyebrow"><Icon.doc className="stat-ico" /> Novas movimentações</div>
          <div className="stat-num">{resumo ? resumo.novas_movimentacoes : "—"}</div>
          <div className="stat-foot">
            {resumo ? `em ${resumo.processos_com_novidade} processo(s) · últimos ${resumo.janela_dias} dias` : "carregando…"}
          </div>
        </div>
        <div className="recent-card">
          <div className="recent-head">Últimos adicionados</div>
          {!resumo ? (
            <div className="recent-empty">Carregando…</div>
          ) : resumo.ultimos.length === 0 ? (
            <div className="recent-empty">Nenhum processo ainda. Adicione o primeiro abaixo.</div>
          ) : (
            resumo.ultimos.map((p) => (
              <div key={p.numero_cnj} className="recent-item" onClick={() => navigate(`/processos/${p.numero_cnj}`)}>
                <div style={{ minWidth: 0 }}>
                  <div className="recent-num">{mascararNumero(p.numero_cnj)}</div>
                  <div className="recent-meta">
                    {tribunalNome(p.tribunal_alias)}
                    {p.classe_nome ? ` · ${p.classe_nome}` : ""}
                    {!p.coletado ? " · não coletado" : ""}
                  </div>
                </div>
                <div className="recent-right">
                  <div><strong>{p.total_movimentos}</strong> mov.</div>
                  <div className="recent-meta">{p.criado_em ? `add. ${fmtRelativo(p.criado_em)}` : ""}</div>
                </div>
              </div>
            ))
          )}
        </div>
      </div>

      {/* Processos que sofreram movimentação nova na janela */}
      <div className="novid-card">
        <div className="novid-head">
          <Icon.doc width={17} height={17} style={{ color: "var(--accent-2)" }} />
          <h2>Processos com movimentação nova</h2>
          <span className="novid-count">{resumo ? resumo.processos_com_novidade : "—"}</span>
          {resumo && <span className="hint">últimos {resumo.janela_dias} dias</span>}
        </div>
        {!resumo ? (
          <div className="novid-empty">Carregando…</div>
        ) : resumo.com_novidade.length === 0 ? (
          <div className="novid-empty">Nenhum processo com movimentação nova na janela. Assim que o sistema detectar novidades, elas aparecem aqui.</div>
        ) : (
          <div className="novid-list">
            {resumo.com_novidade.map((p) => (
              <div key={p.numero_cnj} className="novid-item" onClick={() => navigate(`/processos/${p.numero_cnj}`)}>
                <div style={{ minWidth: 0 }}>
                  <div className="novid-num">{mascararNumero(p.numero_cnj)}</div>
                  <div className="novid-meta">
                    {tribunalNome(p.tribunal_alias)}
                    {p.classe_nome ? ` · ${p.classe_nome}` : ""}
                  </div>
                </div>
                <div className="novid-right">
                  <span className="novid-badge"><Icon.doc width={12} height={12} /> {p.novas} nova(s)</span>
                  <span className="novid-when">{p.ultima ? fmtRelativo(p.ultima) : ""}</span>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="grid-2">
        {/* Registro */}
        <div className="card">
          <div className="card-head"><h2>Monitorar um processo</h2></div>
          <form className="card-pad" onSubmit={registrar}>
            <div className="field">
              <label>Número do processo (CNJ)</label>
              <input
                className="input mono" placeholder="0000000-00.0000.0.00.0000"
                value={form.numero_cnj} onChange={set("numero_cnj")} autoComplete="off"
              />
              <span className="help">O tribunal é identificado automaticamente pelo número.</span>
            </div>
            <div className="row">
              <div className="field">
                <label>OAB <span className="help">(opcional)</span></label>
                <input className="input" placeholder="000000/UF" value={form.oab} onChange={set("oab")} />
              </div>
              <div className="field">
                <label>Frequência (horas)</label>
                <input className="input" type="number" min="1" value={form.freq_horas} onChange={set("freq_horas")} />
              </div>
            </div>
            <div className="field">
              <label>E-mail para avisos <span className="help">(opcional)</span></label>
              <input className="input" type="email" placeholder="voce@exemplo.com" value={form.notificar_email} onChange={set("notificar_email")} />
            </div>
            <button className="btn" disabled={registrando} style={{ marginTop: 6 }}>
              {registrando ? <span className="spinner" /> : <Icon.plus />}
              Adicionar ao monitoramento
            </button>
          </form>
        </div>

        {/* Verificação manual */}
        <div className="card">
          <div className="card-head"><h2>Verificar agora</h2><span className="hint">Consulta imediata</span></div>
          <form className="card-pad" onSubmit={verificar}>
            <div className="field">
              <label>Número do processo (CNJ)</label>
              <input className="input mono" placeholder="0000000-00.0000.0.00.0000" value={numVerif} onChange={(e) => setNumVerif(e.target.value)} autoComplete="off" />
              <span className="help">Consulta o Datajud na hora e mostra se há movimentação nova. Se ainda não estiver na lista, será adicionado ao monitoramento.</span>
            </div>
            <button className="btn" disabled={verificando}>
              {verificando ? <span className="spinner" /> : <Icon.refresh />}
              Verificar movimentações
            </button>
            {banner}
            {proc && proc.movimentos?.length > 0 && (
              <div style={{ marginTop: 20 }}>
                <div className="section-title">Movimentações</div>
                <Timeline movimentos={proc.movimentos} publicacoes={proc.publicacoes} />
              </div>
            )}
          </form>
        </div>
      </div>
    </Layout>
  );
}
