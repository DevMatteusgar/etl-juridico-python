import { useState } from "react";
import { useNavigate } from "react-router-dom";
import Layout from "../components/Layout.jsx";
import Timeline from "../components/Timeline.jsx";
import { Icon } from "../components/icons.jsx";
import { useToast } from "../components/Toast.jsx";
import { api } from "../lib/api.js";
import { mascararNumero } from "../lib/format.js";

export default function Home() {
  const toast = useToast();
  const navigate = useNavigate();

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
