import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import Layout from "../components/Layout.jsx";
import Timeline from "../components/Timeline.jsx";
import { Icon } from "../components/icons.jsx";
import { useToast } from "../components/Toast.jsx";
import { api } from "../lib/api.js";
import { fmtData, mascararNumero, tribunalNome } from "../lib/format.js";

export default function ProcessoDetalhe() {
  const { numero } = useParams();
  const navigate = useNavigate();
  const toast = useToast();
  const [proc, setProc] = useState(null);
  const [estado, setEstado] = useState("carregando"); // carregando | ok | naocoletado | erro
  const [verificando, setVerificando] = useState(false);

  async function carregar() {
    setEstado("carregando");
    try {
      setProc(await api.obterProcesso(numero));
      setEstado("ok");
    } catch (err) {
      setEstado(err.status === 404 ? "naocoletado" : "erro");
    }
  }
  useEffect(() => { carregar(); }, [numero]);

  async function verificar() {
    setVerificando(true);
    try {
      const res = await api.verificar(numero);
      toast(res.mensagem);
      for (let i = 0; i < 6; i++) {
        await new Promise((r) => setTimeout(r, 1000));
        try { const p = await api.obterProcesso(numero); setProc(p); setEstado("ok"); if (res.houve_mudanca && p.movimentos?.length) break; } catch (_) {}
      }
    } catch (err) {
      toast(err.message, "err");
    } finally {
      setVerificando(false);
    }
  }

  const publicacoes = proc?.publicacoes || [];
  const dje = publicacoes.length;

  return (
    <Layout titulo="Processo" subtitulo={mascararNumero(numero)}>
      <a className="back-link" onClick={() => navigate("/processos")} style={{ cursor: "pointer" }}>
        <Icon.chevronLeft /> Voltar à lista
      </a>

      {estado === "carregando" && <div className="card"><div className="empty"><span className="spinner dark" style={{ margin: "0 auto" }} /></div></div>}

      {estado === "erro" && <div className="card"><div className="empty"><div className="big">Erro ao carregar o processo</div></div></div>}

      {estado === "naocoletado" && (
        <div className="card"><div className="empty">
          <div className="big">Processo ainda não coletado</div>
          <div>Esse número está monitorado, mas o Datajud ainda não retornou dados — ou o processo não está na base.</div>
          <button className="btn" onClick={verificar} disabled={verificando} style={{ marginTop: 18 }}>
            {verificando ? <span className="spinner" /> : <Icon.refresh />} Verificar agora
          </button>
        </div></div>
      )}

      {estado === "ok" && proc && (
        <div className="grid-2">
          <div className="stack">
            <div className="card">
              <div className="card-head">
                <h2>Capa do processo</h2>
                <button className="btn sm" onClick={verificar} disabled={verificando}>
                  {verificando ? <span className="spinner" /> : <Icon.refresh />} Verificar
                </button>
              </div>
              <div className="card-pad">
                <div className="mono" style={{ fontSize: 16, fontWeight: 600, marginBottom: 16 }}>{mascararNumero(proc.numero_cnj)}</div>
                <dl className="kv">
                  <dt>Tribunal</dt><dd>{proc.tribunal || tribunalNome(proc.tribunal_alias)}</dd>
                  <dt>Classe</dt><dd>{proc.classe_nome || "—"}</dd>
                  <dt>Órgão julgador</dt><dd>{proc.orgao_julgador || "—"}</dd>
                  <dt>Sistema</dt><dd>{proc.sistema || "—"}</dd>
                  <dt>Grau</dt><dd>{proc.grau || "—"}</dd>
                  <dt>Ajuizamento</dt><dd>{fmtData(proc.data_ajuizamento)}</dd>
                  <dt>Últ. atualização</dt><dd>{fmtData(proc.ultima_atualizacao, true)}</dd>
                  <dt>Últ. verificação</dt>
                  <dd>
                    <span style={{ display: "inline-flex", alignItems: "center", gap: 7 }}>
                      <span className="dot green pulse" /> {fmtData(proc.last_checked_at, true)}
                    </span>
                  </dd>
                </dl>
                {proc.needs_review && (
                  <div className="result-banner warn" style={{ marginTop: 16 }}>
                    <Icon.alert />
                    <div><div className="rb-tit">Em revisão</div><div className="rb-sub">{proc.review_motivo || "Falha de normalização — dado bruto preservado."}</div></div>
                  </div>
                )}
              </div>
            </div>

            <div className="card card-pad">
              <div className="section-title"><Icon.doc /> Publicações no DJEN</div>
              {dje === 0 ? (
                <div className="muted" style={{ fontSize: 13 }}>
                  Nenhuma publicação correlacionada. Processos anteriores à adoção do DJEN podem não ter publicações no diário nacional.
                </div>
              ) : (
                <div className="muted" style={{ fontSize: 13 }}>
                  {dje} publicação(ões) — exibidas na linha do tempo, ligadas ao movimento correspondente.
                </div>
              )}
            </div>
          </div>

          <div className="card">
            <div className="card-head">
              <h2>Linha do tempo</h2>
              <span className="hint">{proc.movimentos.length} movimentos · {dje} no DJEN</span>
            </div>
            <div className="card-pad">
              <Timeline movimentos={proc.movimentos} publicacoes={publicacoes} />
            </div>
          </div>
        </div>
      )}
    </Layout>
  );
}
