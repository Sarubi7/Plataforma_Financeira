"use client";

import { clsx } from "clsx";

import { fmtPrice } from "@/lib/format";

type Props = {
  low: number | null;
  high: number | null;
  mean: number | null;
  median: number | null;
  price: number | null;
};

const MIN_GAP_PCT = 13; // distância horizontal mínima (%) p/ não sobrepor boxes na mesma linha

type Row = "above" | "below";
type Marker = { key: string; v: number; xPct: number; label: string; color: string; row: Row };

function resolveRows(
  candidates: { key: string; v: number; xPct: number; label: string; color: string; prefer: Row }[],
) {
  const placed: Marker[] = [];
  for (const c of candidates) {
    let row = c.prefer;
    const collides = (r: Row) => placed.some((p) => p.row === r && Math.abs(p.xPct - c.xPct) < MIN_GAP_PCT);
    if (collides(row)) row = row === "above" ? "below" : "above";
    placed.push({ ...c, row });
  }
  return placed;
}

function Box({ m }: { m: Marker }) {
  return (
    <div
      className={clsx(
        "absolute flex -translate-x-1/2 flex-col items-center whitespace-nowrap rounded-md border border-border-strong bg-surface-2 px-2 py-1 text-center shadow-sm",
        m.row === "above" ? "bottom-[calc(100%+8px)]" : "top-[calc(100%+8px)]",
      )}
      style={{ left: `${m.xPct}%` }}
      title={`${m.label}: ${fmtPrice(m.v)}`}
    >
      <span className="tnum text-[12px] font-semibold leading-tight" style={{ color: m.color }}>
        {fmtPrice(m.v)}
      </span>
      <span className="text-[9px] leading-tight text-muted">{m.label}</span>
    </div>
  );
}

export function AnalystRangeChart({ low, high, mean, median, price }: Props) {
  const values = [low, high, mean, median, price].filter((v): v is number => v != null);
  if (values.length < 2) {
    return (
      <div className="flex h-[100px] items-center justify-center text-[12px] text-muted">
        Dados insuficientes para o gráfico de distribuição.
      </div>
    );
  }

  const vMin = Math.min(...values);
  const vMax = Math.max(...values);
  const span = vMax - vMin;

  // Caso degenerado: todos os valores coincidem (típico de cobertura de 1 analista).
  if (span === 0) {
    return (
      <div className="flex h-[100px] flex-col items-center justify-center gap-1.5">
        <div className="h-3 w-3 rounded-full bg-[var(--accent)]" />
        <p className="tnum text-[15px] font-semibold text-primary">{fmtPrice(vMin)}</p>
        <p className="text-[11px] text-muted">
          Preço, alvo e preço atual coincidem — amostra pequena demais para uma distribuição.
        </p>
      </div>
    );
  }

  const pct = (v: number) => ((v - vMin) / span) * 100;
  const discountVsMedianPct =
    median != null && price != null && price !== 0 ? ((median - price) / price) * 100 : null;
  const belowMedian = discountVsMedianPct != null && discountVsMedianPct >= 0;
  const medianPct = median != null ? pct(median) : null;

  // Resolve colisão entre os boxes "Preço atual" (prioridade máxima), "Mediana" e "Média".
  const candidates: { key: string; v: number; xPct: number; label: string; color: string; prefer: Row }[] = [];
  if (price != null) candidates.push({ key: "price", v: price, xPct: pct(price), label: "Atual", color: "var(--text-primary)", prefer: "above" });
  if (median != null) candidates.push({ key: "median", v: median, xPct: pct(median), label: "Mediana", color: "var(--accent)", prefer: "above" });
  if (mean != null) candidates.push({ key: "mean", v: mean, xPct: pct(mean), label: "Média", color: "var(--warn)", prefer: "below" });
  const markers = resolveRows(candidates);

  return (
    <div className="space-y-2.5">
      {discountVsMedianPct != null && (
        <div className="flex justify-end">
          <span
            className={clsx(
              "rounded-md px-2 py-0.5 text-[11px] font-semibold",
              belowMedian ? "bg-[var(--pos-bg)] text-pos" : "bg-[var(--neg-bg)] text-neg",
            )}
          >
            {belowMedian ? "▼" : "▲"} {Math.abs(discountVsMedianPct).toFixed(1)}% vs. mediana
          </span>
        </div>
      )}

      {/* pt/pb fixos (px reais) reservam espaço p/ os boxes acima/abaixo — não escala com a largura,
          por isso fica legível em qualquer tela, diferente de um SVG com viewBox. */}
      <div
        className="relative"
        style={{ paddingTop: 42, paddingBottom: 72 }}
        role="img"
        aria-label="Distribuição de preços-alvo dos analistas comparada ao preço atual"
      >
        <div className="relative h-2.5 rounded-full">
          {/* Zonas de fundo: abaixo/acima do alvo mediano */}
          {medianPct != null && (
            <div className="absolute inset-0 flex overflow-hidden rounded-full">
              <div style={{ width: `${Math.max(0, medianPct)}%`, background: "var(--pos-bg)" }} />
              <div style={{ width: `${Math.max(0, 100 - medianPct)}%`, background: "var(--neg-bg)" }} />
            </div>
          )}

          {/* Faixa de alvos (mín.–máx.) */}
          {low != null && high != null && (
            <div
              className="absolute top-1/2 h-1 -translate-y-1/2 rounded-full bg-[var(--border-strong)]"
              style={{ left: `${pct(low)}%`, right: `${100 - pct(high)}%` }}
            />
          )}
          {low != null && (
            <div
              className="absolute top-1/2 h-3.5 w-0.5 -translate-x-1/2 -translate-y-1/2 bg-[var(--text-muted)]"
              style={{ left: `${pct(low)}%` }}
              title={`Alvo mínimo: ${fmtPrice(low)}`}
            />
          )}
          {high != null && (
            <div
              className="absolute top-1/2 h-3.5 w-0.5 -translate-x-1/2 -translate-y-1/2 bg-[var(--text-muted)]"
              style={{ left: `${pct(high)}%` }}
              title={`Alvo máximo: ${fmtPrice(high)}`}
            />
          )}

          {/* Mediana: linha de referência (o "preço justo" do consenso) */}
          {medianPct != null && (
            <div
              className="absolute top-1/2 w-0.5 -translate-x-1/2 -translate-y-1/2 bg-[var(--accent)]"
              style={{ left: `${medianPct}%`, height: 18 }}
              title={`Alvo mediano (referência): ${fmtPrice(median as number)}`}
            />
          )}

          {/* Média: marcador em diamante */}
          {mean != null && (
            <div
              className="absolute top-1/2 h-2 w-2 -translate-x-1/2 -translate-y-1/2 rotate-45 bg-[var(--warn)]"
              style={{ left: `${pct(mean)}%` }}
              title={`Alvo médio: ${fmtPrice(mean)}`}
            />
          )}

          {/* Preço atual: linha + círculo — o elemento mais destacado */}
          {price != null && (
            <>
              <div
                className="absolute top-1/2 w-0.5 -translate-x-1/2 -translate-y-1/2 bg-[var(--text-primary)]"
                style={{ left: `${pct(price)}%`, height: 22 }}
              />
              <div
                className="absolute top-1/2 h-3 w-3 -translate-x-1/2 -translate-y-1/2 rounded-full bg-[var(--text-primary)] ring-2 ring-[var(--bg-surface)]"
                style={{ left: `${pct(price)}%` }}
                title={`Preço atual: ${fmtPrice(price)}`}
              />
            </>
          )}

          {markers.map((m) => (
            <Box key={m.key} m={m} />
          ))}

          {low != null && high != null && Math.abs(pct(high) - pct(low)) < 8 ? (
            // Mín. e máx. coincidem (ou quase) — um único rótulo centralizado evita sobrepor texto.
            <span
              className="absolute -translate-x-1/2 whitespace-nowrap text-[11px] font-medium text-secondary"
              style={{ left: `${pct(low)}%`, top: "calc(100% + 46px)" }}
            >
              {fmtPrice(low)}
            </span>
          ) : (
            <>
              {low != null && (
                <span
                  className="absolute whitespace-nowrap text-[11px] font-medium text-secondary"
                  style={{ left: `${pct(low)}%`, top: "calc(100% + 46px)" }}
                >
                  {fmtPrice(low)}
                </span>
              )}
              {high != null && (
                <span
                  className="absolute -translate-x-full whitespace-nowrap text-[11px] font-medium text-secondary"
                  style={{ left: `${pct(high)}%`, top: "calc(100% + 46px)" }}
                >
                  {fmtPrice(high)}
                </span>
              )}
            </>
          )}
        </div>
      </div>

      <div className="flex items-center justify-between text-[10px] text-muted">
        <span className="text-pos">◂ abaixo do alvo mediano</span>
        <span className="text-neg">acima do alvo mediano ▸</span>
      </div>
    </div>
  );
}
