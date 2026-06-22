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

// Garante a máscara NNNNNNN-DD.AAAA.J.TR.OOOO mesmo se vier só com dígitos.
export function mascararNumero(num) {
  if (!num) return "";
  const d = num.replace(/\D/g, "");
  if (d.length !== 20) return num;
  return `${d.slice(0, 7)}-${d.slice(7, 9)}.${d.slice(9, 13)}.${d.slice(13, 14)}.${d.slice(14, 16)}.${d.slice(16, 20)}`;
}
