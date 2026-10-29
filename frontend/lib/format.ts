const nf = (opts: Intl.NumberFormatOptions) => new Intl.NumberFormat("pt-BR", opts);

const dec2 = nf({ minimumFractionDigits: 2, maximumFractionDigits: 2 });
const dec0 = nf({ maximumFractionDigits: 0 });
const pct2 = nf({ minimumFractionDigits: 2, maximumFractionDigits: 2, signDisplay: "exceptZero" });

export function fmtNumber(v: number | null | undefined, digits = 2): string {
  if (v == null || Number.isNaN(v)) return "—";
  return nf({ minimumFractionDigits: digits, maximumFractionDigits: digits }).format(v);
}

export function fmtPrice(v: number | null | undefined, currency = "BRL"): string {
  if (v == null || Number.isNaN(v)) return "—";
  return nf({ style: "currency", currency }).format(v);
}

export function fmtPoints(v: number | null | undefined): string {
  if (v == null || Number.isNaN(v)) return "—";
  return dec0.format(v);
}

export function fmtChangePct(v: number | null | undefined): string {
  if (v == null || Number.isNaN(v)) return "—";
  return `${pct2.format(v)}%`;
}

export function fmtByUnit(v: number | null | undefined, unit: string): string {
  if (v == null || Number.isNaN(v)) return "—";
  switch (unit) {
    case "pts":
      return dec0.format(v);
    case "BRL":
      return dec2.format(v);
    case "% a.a.":
    case "% a.d.":
    case "% 12m":
    case "% mês":
      return `${dec2.format(v)}%`;
    default:
      return dec2.format(v);
  }
}

export function fmtCompact(v: number | null | undefined): string {
  if (v == null || Number.isNaN(v)) return "—";
  const abs = Math.abs(v);
  if (abs >= 1e12) return `${dec2.format(v / 1e12)} tri`;
  if (abs >= 1e9) return `${dec2.format(v / 1e9)} bi`;
  if (abs >= 1e6) return `${dec2.format(v / 1e6)} mi`;
  if (abs >= 1e3) return `${dec0.format(v / 1e3)} mil`;
  return dec0.format(v);
}

export function fmtDate(iso: string | null | undefined): string {
  if (!iso) return "—";
  // data pura (AAAA-MM-DD): não passar por Date, que a lê como UTC e volta 1 dia no Brasil
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso);
  if (m) return `${m[3]}/${m[2]}/${m[1]}`;
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "—";
  return d.toLocaleDateString("pt-BR");
}

export function fmtDateTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "—";
  return d.toLocaleString("pt-BR", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function changeTone(v: number | null | undefined): "pos" | "neg" | "flat" {
  if (v == null || Number.isNaN(v) || Math.abs(v) < 0.005) return "flat";
  return v > 0 ? "pos" : "neg";
}

/** Formata uma métrica fundamentalista conforme a unidade da API. */
export function fmtMetric(
  v: number | null | undefined,
  unit: "pct" | "ratio" | "x" | "currency" | "shares" | "price" | string,
): string {
  if (v == null || Number.isNaN(v)) return "—";
  switch (unit) {
    case "pct":
      return `${dec2.format(v * 100)}%`;
    case "x":
      return `${dec2.format(v)}×`;
    case "ratio":
      return dec2.format(v);
    case "price":
      return fmtPrice(v);
    case "currency":
      return `R$ ${fmtCompact(v)}`;
    case "shares":
      return fmtCompact(v);
    default:
      return dec2.format(v);
  }
}

export function scoreTone(v: number | null | undefined): "pos" | "warn" | "neg" | "flat" {
  if (v == null) return "flat";
  if (v >= 65) return "pos";
  if (v >= 45) return "warn";
  return "neg";
}
