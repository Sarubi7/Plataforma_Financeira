"use client";

import { useState } from "react";

import { clsx } from "clsx";
import {
  Area,
  AreaChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { usePortfolioRisk } from "@/lib/hooks";
import { fmtDate } from "@/lib/format";
import type { NamedComponent, RiskResponse } from "@/lib/types";
import { Card } from "@/components/ui/primitives";
import { EmptyState, ErrorState, LoadingCard } from "@/components/ui/states";
import { CorrelationMatrix } from "./CorrelationMatrix";

const WINDOWS = [
  { label: "3M", days: 63 },
  { label: "6M", days: 126 },
  { label: "1A", days: 252 },
  { label: "2A", days: 504 },
];

const SEV_TONE: Record<string, string> = {
  HIGH: "border-neg/40 bg-[var(--neg-bg)] text-neg",
  MEDIUM: "border-warn/40 bg-[var(--warn-bg)] text-warn",
  LOW: "border-border-subtle bg-surface-2/50 text-secondary",
};

function Metric({
  label,
  value,
  sub,
  tone,
}: {
  label: string;
  value: string;
  sub?: string;
  tone?: string;
}) {
  return (
    <Card className="p-3">
      <p className="text-[11px] uppercase tracking-wide text-muted">{label}</p>
      <p className={clsx("tnum text-lg font-semibold", tone ?? "text-primary")}>{value}</p>
      {sub && <p className="text-[11px] text-muted">{sub}</p>}
    </Card>
  );
}

function Bars({ components }: { components: NamedComponent[] }) {
  return (
    <div className="space-y-2">
      {components.map((c) => (
        <div key={c.name}>
          <div className="flex justify-between text-[12px]">
            <span className="text-secondary">
              {c.name} <span className="text-muted">({c.weight < 1 ? Math.round(c.weight * 100) : c.weight}%)</span>
            </span>
            <span className="tnum text-primary">{c.value.toFixed(0)}/100</span>
          </div>
          <div className="mt-1 h-1.5 overflow-hidden rounded bg-inset">
            <div className="h-full bg-accent" style={{ width: `${Math.max(2, Math.min(100, c.value))}%` }} />
          </div>
        </div>
      ))}
    </div>
  );
}

function pct(v: number | null | undefined, digits = 1): string {
  return v == null ? "—" : `${v.toFixed(digits)}%`;
}

export function RiskCenter({ portfolioId }: { portfolioId: number }) {
  const [win, setWin] = useState(252);
  const { data, isLoading, isError, error, refetch } = usePortfolioRisk(portfolioId, win);

  if (isLoading) return <LoadingCard rows={8} />;
  if (isError || !data)
    return (
      <Card>
        <ErrorState error={error} onRetry={() => refetch()} />
      </Card>
    );

  const r: RiskResponse = data;

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <div className="flex gap-1">
          {WINDOWS.map((w) => (
            <button
              key={w.days}
              onClick={() => setWin(w.days)}
              className={clsx(
                "rounded px-2 py-1 text-[12px]",
                win === w.days ? "bg-surface-2 text-primary" : "text-muted hover:text-secondary",
              )}
            >
              {w.label}
            </button>
          ))}
        </div>
        {r.as_of && <span className="text-[11px] text-muted">janela {r.window_days} pregões · até {fmtDate(r.as_of)}</span>}
      </div>

      {!r.data_sufficient ? (
        <Card>
          <EmptyState message={r.note ?? "Dados insuficientes para a análise de risco."} />
        </Card>
      ) : (
        <>
          {r.note && (
            <p className="rounded-md border border-border-subtle bg-surface-2/40 p-2.5 text-[12px] text-secondary">
              {r.note}
            </p>
          )}

          {r.alerts.length > 0 && (
            <div className="space-y-2">
              {r.alerts.map((a, i) => (
                <div key={i} className={clsx("rounded-md border p-3 text-[13px]", SEV_TONE[a.severity])}>
                  <p className="font-medium">⚠ {a.title}</p>
                  <p className="mt-0.5 text-[12px] opacity-90">{a.detail}</p>
                </div>
              ))}
            </div>
          )}

          <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
            <Metric label="Volatilidade (a.a.)" value={pct(r.volatility_annual_pct)} />
            <Metric
              label="Sharpe"
              value={r.sharpe == null ? "—" : r.sharpe.toFixed(2)}
              sub={`ret. ${pct(r.return_annual_pct)} · ${r.risk_free_label} ${pct(r.risk_free_annual_pct)}`}
              tone={r.sharpe != null && r.sharpe >= 1 ? "text-pos" : undefined}
            />
            <Metric
              label="Max Drawdown"
              value={pct(r.max_drawdown_pct, 1)}
              sub={
                r.drawdown_peak
                  ? `${fmtDate(r.drawdown_peak)} → ${fmtDate(r.drawdown_trough)}${r.drawdown_recovered ? " · recuperado" : " · não recuperado"}`
                  : undefined
              }
              tone="text-neg"
            />
            <Metric label="Beta (vs IBOV)" value={r.beta == null ? "—" : r.beta.toFixed(2)} />
          </div>

          {r.underwater.length > 2 && (
            <Card className="p-4">
              <p className="mb-2 text-[10px] font-semibold uppercase tracking-wider text-muted">
                Underwater (drawdown ao longo do tempo)
              </p>
              <div className="h-40">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={r.underwater} margin={{ top: 4, right: 6, bottom: 0, left: 0 }}>
                    <XAxis
                      dataKey="date"
                      tick={{ fontSize: 10, fill: "var(--text-muted)" }}
                      tickFormatter={(d) => fmtDate(d).slice(3)}
                      minTickGap={44}
                      axisLine={{ stroke: "var(--border-subtle)" }}
                      tickLine={false}
                    />
                    <YAxis
                      width={40}
                      tick={{ fontSize: 10, fill: "var(--text-muted)" }}
                      tickFormatter={(v) => `${v}%`}
                      axisLine={false}
                      tickLine={false}
                    />
                    <Tooltip
                      contentStyle={{
                        background: "var(--bg-surface)",
                        border: "1px solid var(--border-strong)",
                        borderRadius: 8,
                        fontSize: 12,
                      }}
                      labelFormatter={(d) => fmtDate(String(d))}
                      formatter={(v: number) => [`${v.toFixed(1)}%`, "Drawdown"]}
                    />
                    <Area dataKey="dd" stroke="var(--neg)" fill="var(--neg)" fillOpacity={0.15} strokeWidth={1.2} />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </Card>
          )}

          <div className="grid gap-3 lg:grid-cols-2">
            {r.concentration && (
              <Card className="p-4">
                <p className="mb-3 text-[10px] font-semibold uppercase tracking-wider text-muted">
                  Concentração
                </p>
                <div className="grid grid-cols-3 gap-2 text-center">
                  {[
                    ["Maior ativo", r.concentration.top1],
                    ["3 maiores", r.concentration.top3],
                    ["5 maiores", r.concentration.top5],
                  ].map(([l, v]) => (
                    <div key={l as string} className="rounded bg-surface-2/40 p-2">
                      <p className="tnum text-[15px] font-medium">{(v as number).toFixed(0)}%</p>
                      <p className="text-[10px] text-muted">{l}</p>
                    </div>
                  ))}
                </div>
                <p className="mt-2 text-[11px] text-muted">
                  HHI = {r.concentration.hhi.toFixed(2)}{" "}
                  {r.concentration.hhi > 0.18 ? "· acima de 0,18: pouco diversificada" : "· referência: 0,18"}
                </p>
                <ul className="mt-2 space-y-1 text-[12px]">
                  {r.concentration.by_sector.map((s) => (
                    <li key={s.sector} className="flex justify-between">
                      <span className="text-secondary">{s.sector}</span>
                      <span className="tnum text-muted">{s.weight.toFixed(1)}%</span>
                    </li>
                  ))}
                </ul>
              </Card>
            )}

            {r.diversification && (
              <Card className="p-4">
                <p className="mb-2 text-[10px] font-semibold uppercase tracking-wider text-muted">
                  Diversification Indicator
                </p>
                <p className="tnum text-3xl font-semibold text-primary">
                  {r.diversification.score.toFixed(0)}
                  <span className="text-base text-muted">/100</span>
                </p>
                <div className="mt-3">
                  <Bars components={r.diversification.components} />
                </div>
              </Card>
            )}
          </div>

          {r.correlation && r.correlation.tickers.length >= 2 && (
            <Card className="p-4">
              <p className="mb-2 text-[10px] font-semibold uppercase tracking-wider text-muted">
                Matriz de correlação · retornos diários · média {r.correlation.avg?.toFixed(2) ?? "—"}
              </p>
              <CorrelationMatrix tickers={r.correlation.tickers} matrix={r.correlation.matrix} />
              {r.correlation.high_pairs.length > 0 && (
                <p className="mt-2 text-[11px] text-warn">
                  Pares muito correlacionados (&ge; 0,7):{" "}
                  {r.correlation.high_pairs.map((p) => `${p.a}/${p.b} (${p.rho.toFixed(2)})`).join(", ")}
                </p>
              )}
            </Card>
          )}

          <div className="grid gap-3 lg:grid-cols-2">
            {r.risk_score && (
              <Card className="p-4">
                <div className="mb-3 flex items-center gap-3">
                  <span className="tnum text-3xl font-semibold text-primary">
                    {r.risk_score.value.toFixed(0)}
                  </span>
                  <div>
                    <p className="text-[13px] font-medium">Risk Score · {r.risk_score.band}</p>
                    <p className="text-[10px] text-muted">
                      maior = mais arriscado · metodologia {r.methodology_version}
                    </p>
                  </div>
                </div>
                <Bars components={r.risk_score.components} />
              </Card>
            )}

            {r.contributions.length > 0 && (
              <Card className="p-4">
                <p className="mb-2 text-[10px] font-semibold uppercase tracking-wider text-muted">
                  Contribuição ao risco
                </p>
                <table className="w-full text-[12px]">
                  <thead>
                    <tr className="text-[10px] uppercase text-muted">
                      <th className="py-1 text-left font-medium">Ativo</th>
                      <th className="py-1 text-right font-medium">Peso</th>
                      <th className="py-1 text-right font-medium">Risco</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border-subtle">
                    {r.contributions.map((c) => (
                      <tr key={c.ticker}>
                        <td className="py-1.5 text-primary">{c.ticker}</td>
                        <td className="tnum py-1.5 text-right text-muted">{c.weight.toFixed(1)}%</td>
                        <td className="tnum py-1.5 text-right text-secondary">
                          {c.risk_contribution.toFixed(1)}%
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </Card>
            )}
          </div>

          <p className="border-t border-border-subtle pt-4 text-[11px] leading-relaxed text-muted">
            Todas as métricas usam retornos diários (Adj Close) na janela indicada. Sharpe usa o{" "}
            {r.risk_free_label} como taxa livre de risco. Conteúdo informacional, não é recomendação.
          </p>
        </>
      )}
    </div>
  );
}
