"use client";

import type { RecommendationCounts } from "@/lib/types";

type Segment = {
  key: "strong_buy" | "buy" | "hold" | "sell" | "strong_sell";
  label: string;
  color: string;
};

const SEGMENTS: Segment[] = [
  { key: "strong_buy", label: "Compra forte", color: "#16a34a" },
  { key: "buy", label: "Compra", color: "#4ade80" },
  { key: "hold", label: "Neutro", color: "#94a3b8" },
  { key: "sell", label: "Venda", color: "#f87171" },
  { key: "strong_sell", label: "Venda forte", color: "#dc2626" },
];

const MONTH_ABBR = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];

function periodToMonthLabel(period: string, asOf: string): string {
  const match = /^(-?\d+)m$/.exec(period);
  const offset = match ? parseInt(match[1], 10) : 0;
  const base = new Date(`${asOf}T00:00:00`);
  if (Number.isNaN(base.getTime())) return period;
  const d = new Date(base.getFullYear(), base.getMonth() + offset, 1);
  return MONTH_ABBR[d.getMonth()];
}

export function RecommendationTrendChart({ trend, asOf }: { trend: RecommendationCounts[]; asOf: string }) {
  // API devolve do mês mais recente para o mais antigo (0m, -1m, -2m, -3m) — inverte p/ ordem cronológica.
  const rows = [...trend].reverse().filter((r) => r.total > 0);

  if (rows.length === 0) {
    return (
      <p className="py-6 text-center text-[13px] text-muted">
        Sem histórico de recomendações por período para este ativo.
      </p>
    );
  }

  return (
    <div className="flex flex-wrap items-end gap-6">
      <div className="flex flex-1 items-end justify-around gap-4 sm:justify-start">
        {rows.map((r) => (
          <div key={r.period} className="flex flex-col items-center gap-1.5">
            <span className="tnum text-[11px] font-semibold text-primary">{r.total}</span>
            <div
              className="flex h-[120px] w-9 flex-col overflow-hidden rounded-md bg-surface-2"
              title={`${r.total} analista${r.total === 1 ? "" : "s"}`}
            >
              {SEGMENTS.map((s) => {
                const count = r[s.key];
                if (!count) return null;
                return (
                  <div
                    key={s.key}
                    style={{ flexGrow: count, background: s.color }}
                    title={`${s.label}: ${count} (${r.distribution_pct[s.key] ?? 0}%)`}
                  />
                );
              })}
            </div>
            <span className="text-[10px] capitalize text-muted">{periodToMonthLabel(r.period, asOf)}</span>
          </div>
        ))}
      </div>
      <div className="flex shrink-0 flex-col gap-1.5">
        {SEGMENTS.map((s) => (
          <span key={s.key} className="flex items-center gap-1.5 text-[11px] text-secondary">
            <span className="h-2 w-2 shrink-0 rounded-full" style={{ background: s.color }} />
            {s.label}
          </span>
        ))}
      </div>
    </div>
  );
}
