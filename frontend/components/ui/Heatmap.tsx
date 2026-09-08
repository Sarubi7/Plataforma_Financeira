"use client";

import { useMemo, useState } from "react";

import { clsx } from "clsx";

import type { MarketMapNode } from "@/lib/types";
import { fmtChangePct, fmtCompact } from "@/lib/format";

// Cor divergente: vermelho -> cinza -> verde, com base na variação %.
function tileColor(change: number | null): string {
  if (change == null) return "var(--bg-surface-2)";
  const c = Math.max(-4, Math.min(4, change)) / 4; // -1..1
  if (Math.abs(change) < 0.05) return "var(--bg-surface-2)";
  const pos = "34, 197, 94";
  const neg = "239, 68, 68";
  const rgb = c > 0 ? pos : neg;
  const alpha = 0.12 + Math.abs(c) * 0.5;
  return `rgba(${rgb}, ${alpha.toFixed(2)})`;
}

// Layout squarified simplificado: fatia por linhas de altura proporcional.
function rows(nodes: MarketMapNode[], targetPerRow = 6) {
  const out: MarketMapNode[][] = [];
  for (let i = 0; i < nodes.length; i += targetPerRow) {
    out.push(nodes.slice(i, i + targetPerRow));
  }
  return out;
}

export function Heatmap({ nodes }: { nodes: MarketMapNode[] }) {
  const [hover, setHover] = useState<MarketMapNode | null>(null);

  const prepared = useMemo(() => {
    const withCap = nodes.filter((n) => n.market_cap && n.change_pct != null);
    const source = withCap.length >= 8 ? withCap : nodes.filter((n) => n.change_pct != null);
    return [...source].sort((a, b) => (b.market_cap ?? 0) - (a.market_cap ?? 0)).slice(0, 48);
  }, [nodes]);

  if (prepared.length === 0) {
    return (
      <p className="p-6 text-center text-[13px] text-muted">
        Sem preços suficientes para o mapa. Clique em Atualizar dados.
      </p>
    );
  }

  const maxCap = Math.max(...prepared.map((n) => n.market_cap ?? 1));

  return (
    <div className="relative">
      <div className="flex flex-col gap-1 p-1">
        {rows(prepared).map((row, ri) => {
          const rowCap = row.reduce((s, n) => s + (n.market_cap ?? maxCap * 0.2), 0);
          return (
            <div key={ri} className="flex gap-1" style={{ height: 84 }}>
              {row.map((n) => {
                const w = ((n.market_cap ?? maxCap * 0.2) / rowCap) * 100;
                return (
                  <button
                    key={n.ticker}
                    onMouseEnter={() => setHover(n)}
                    onMouseLeave={() => setHover(null)}
                    className={clsx(
                      "flex min-w-[52px] flex-col justify-center overflow-hidden rounded-[3px] px-1.5 text-left",
                      "border border-black/20 transition-[filter] hover:brightness-125",
                    )}
                    style={{ flexBasis: `${w}%`, backgroundColor: tileColor(n.change_pct) }}
                  >
                    <span className="tnum truncate text-[11px] font-semibold text-primary">
                      {n.ticker}
                    </span>
                    <span className="tnum truncate text-[10px] text-primary/80">
                      {fmtChangePct(n.change_pct)}
                    </span>
                  </button>
                );
              })}
            </div>
          );
        })}
      </div>

      {hover && (
        <div className="pointer-events-none absolute right-2 top-2 rounded-md border border-border-strong bg-surface px-3 py-2 text-[11px] shadow-lg">
          <div className="font-semibold text-primary">
            {hover.ticker} <span className="font-normal text-muted">{hover.name}</span>
          </div>
          <div className="text-secondary">{hover.sector ?? "—"}</div>
          <div className="tnum mt-1 text-secondary">
            var. {fmtChangePct(hover.change_pct)} · market cap R$ {fmtCompact(hover.market_cap)}
          </div>
        </div>
      )}
    </div>
  );
}
