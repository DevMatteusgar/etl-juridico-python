// Utilitários de apresentação.

export function tribunalNome(alias) {
  if (!alias) return "—";
  // api_publica_tjba -> TJBA ; api_publica_trf1 -> TRF1 ; api_publica_tre-ba -> TRE-BA
  const s = alias.replace(/^api_publica_/, "");
  return s.toUpperCase();
}

export function fmtData(iso, comHora = false) {
  if (!iso) return "—";
  const d = new Date(iso);
  if (isNaN(d)) return "—";
  const opts = comHora
    ? { day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" }
    : { day: "2-digit", month: "2-digit", year: "numeric" };
  return d.toLocaleString("pt-BR", opts);
}

export function fmtRelativo(iso) {
  if (!iso) return "—";
  const d = new Date(iso);
  const diff = (Date.now() - d.getTime()) / 1000;
  if (diff < 60) return "agora";
  if (diff < 3600) return `há ${Math.floor(diff / 60)} min`;
  if (diff < 86400) return `há ${Math.floor(diff / 3600)} h`;
  if (diff < 172800) return "ontem";
  return fmtData(iso);
}

// Formatação completa NNNNNNN-DD.AAAA.J.TR.OOOO (sem ocultar nada).
// Mantida para uso interno; a exibição usa mascararNumero (com ocultação).
export function formatarNumero(num) {
  if (!num) return "";
  const d = num.replace(/\D/g, "");
  if (d.length !== 20) return num;
  return `${d.slice(0, 7)}-${d.slice(7, 9)}.${d.slice(9, 13)}.${d.slice(13, 14)}.${d.slice(14, 16)}.${d.slice(16, 20)}`;
}

// Máscara de privacidade do número de processo.
// Oculta o número sequencial, o dígito verificador e a unidade de origem,
// mantendo visíveis ano, segmento e tribunal:
//   0107672-49.2023.8.05.0001  ->  XXXXXXX-XX.2023.8.05.XXXX
export function mascararNumero(num) {
  if (!num) return "";
  const d = num.replace(/\D/g, "");
  if (d.length !== 20) return num;
  const ano = d.slice(9, 13);
  const segmento = d.slice(13, 14);
  const tribunal = d.slice(14, 16);
  return `XXXXXXX-XX.${ano}.${segmento}.${tribunal}.XXXX`;
}

// Aplica a máscara de número de processo dentro de um texto livre,
// tanto no formato com pontuação quanto em 20 dígitos seguidos.
function mascararNumerosEmTexto(texto) {
  return texto
    .replace(/\d{7}-\d{2}\.\d{4}\.\d\.\d{2}\.\d{4}/g, (m) => mascararNumero(m))
    .replace(/\b\d{20}\b/g, (m) => mascararNumero(m));
}

// Máscara para números sensíveis de protocolo em publicações do DJEN.
// Oculta: (1) números de processo CNJ embutidos no texto e (2) números
// rotulados como protocolo (ex.: "protocolo nº 2021.0001.123456"), preservando
// os separadores e trocando só os dígitos por X. Não mexe em datas, valores,
// artigos de lei etc. — só no que está explicitamente marcado como protocolo.
export function mascararTextoPublicacao(texto) {
  if (!texto) return texto;
  let out = mascararNumerosEmTexto(texto);
  out = out.replace(
    /(protocolo(?:\s*(?:n[ºo°.]|de|sob\s+o|:|nº))?\s*)([\d][\d.\-/]{3,})/gi,
    (_m, rotulo, numero) => rotulo + numero.replace(/\d/g, "X")
  );
  return out;
}
