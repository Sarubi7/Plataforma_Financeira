"use client";

import Link from "next/link";
import { useMemo, useState } from "react";

import { useScreener } from "@/lib/hooks";
import { fmtMetric, fmtPrice } from "@/lib/format";
import { Card } from "@/components/ui/primitives";
import { ScoreBadge } from "@/components/ui/ScoreBadge";
import { ErrorState, LoadingCard } from "@/components/ui/states";

type Rule = { metric: string; op: string; value: string };

const METRICS: { key: string; label: string; unit: "pct" | "x" | "ratio" | "currency" }[] = [
  { key: "roe", label: "ROE", unit: "pct" },
  { key: "roic", label: "ROIC", unit: "pct" },
  { key: "net_margin", label: "Margem Líquida", unit: "pct" },
  { key: "dividend_yield", label: "Dividend Yield", unit: "pct" },
  { key: "revenue_cagr_5y", label: "Cresc. Receita 5a", unit: "pct" },
  { key: "pl", label: "P/L", unit: "x" },
  { key: "pvp", label: "P/VP", unit: "x" },
  { key: "ev_ebitda", label: "EV/EBITDA", unit: "x" },
  { key: "net_debt_ebitda", label: "Dívida Líq./EBITDA", unit: "ratio" },
  { key: "fundamental_score", label: "Fundamental Score", unit: "ratio" },
  { key: "market_cap", label: "Valor de Mercado (R$)", unit: "currency" },
];

const OPS = [
  { key: "gte", label: "≥" },
  { key: "gt", label: ">" },
  { key: "lte", label: "≤" },
  { key: "lt", label: "<" },
];

const DEFAULT_RULES: Rule[] = [
  { metric: "roe", op: "gte", value: "0.15" },
  { metric: "pl", op: "lte", value: "15" },
  { metric: "net_debt_ebitda", op: "lte", value: "2.5" },
];

export function Screener() {
  const [rules, setRules] = useState<Rule[]>(DEFAULT_RULES);
  const [sort, setSort] = useState("fundamental_score");

  const criteria = useMemo(
    () =>
      rules
        .filter((r) => r.value.trim() !== "" && !Number.isNaN(Number(r.value)))
        .map((r) => `${r.metric}:${r.op}:${r.value}`)
        .join(","),
    [rules],
  );

  const { data, isLoading, isError, error, refetch } = useScreener(criteria, sort, "desc");

  const update = (i: number, patch: Partial<Rule>) =>
    setRules((rs) => rs.map((r, idx) => (idx === i ? { ...r, ...patch } : r)));

  return (
    <div className="space-y-4">
      <Card className="space-y-2 p-4">
        <p className="text-[10px] font-semibold uppercase tracking-wider text-muted">Critérios</p>
        {rules.map((rule, i) => {
          const meta = METRICS.find((m) => m.key === rule.metric);
          const hint =
            meta?.unit === "pct" ? "fração (0,15 = 15%)" : meta?.unit === "currency" ? "R$" : "";
          return (
            <div key={i} className="flex flex-wrap items-center gap-2">
              <select
                value={rule.metric}
                onChange={(e) => update(i, { metric: e.target.value })}
                className="rounded-md border border-border-subtle bg-inset px-2 py-1.5 text-[13px]"
              >
                {METRICS.map((m) => (
                  <option key={m.key} value={m.key}>
                    {m.label}
                  </option>
                ))}
              </select>
              <select
                value={rule.op}
                onChange={(e) => update(i, { op: e.target.value })}
                className="rounded-md border border-border-subtle bg-inset px-2 py-1.5 text-[13px]"
              >
                {OPS.map((o) => (
                  <option key={o.key} value={o.key}>
                    {o.label}
                  </option>
                ))}
              </select>
              <input
                value={rule.value}
                onChange={(e) => update(i, { value: e.target.value })}
                className="tnum w-24 rounded-md border border-border-subtle bg-inset px-2 py-1.5 text-[13px]"
              />
              {hint && <span className="text-[11px] text-muted">{hint}</span>}
              <button
                onClick={() => setRules((rs) => rs.filter((_, idx) => idx !== i))}
                className="text-[12px] text-muted hover:text-neg"
              >
                remover
              </button>
            </div>
          );
        })}
        <button
          onClick={() => setRules((rs) => [...rs, { metric: "dividend_yield", op: "gte", value: "0.05" }])}
          className="text-[12px] text-accent hover:underline"
        >
          + adicionar critério
        </button>
      </Card>

      {isError ? (
        <Card>
          <ErrorState error={error} onRetry={() => refetch()} />
        </Card>
      ) : isLoading ? (
        <LoadingCard rows={5} />
      ) : (
        <>
          <div className="flex items-center justify-between text-[12px] text-muted">
            <span>
              <strong className="text-primary">{data!.matched}</strong> de {data!.with_data} ativos
              com dado (universo: {data!.total_universe}) atendem a todos os critérios
            </span>
            <select
              value={sort}
              onChange={(e) => setSort(e.target.value)}
              className="rounded-md border border-border-subtle bg-inset px-2 py-1 text-[12px]"
            >
              <option value="fundamental_score">ordenar por Score</option>
              <option value="roe">ordenar por ROE</option>
              <option value="dividend_yield">ordenar por DY</option>
              <option value="pl">ordenar por P/L</option>
            </select>
          </div>
          <Card className="overflow-x-auto">
            <table className="w-full min-w-[720px] text-[13px]">
              <thead>
                <tr className="border-b border-border-subtle text-[11px] uppercase text-muted">
                  <th className="px-3 py-2 text-left font-medium">Ticker</th>
                  <th className="px-3 py-2 text-left font-medium">Empresa</th>
                  <th className="px-3 py-2 text-right font-medium">Preço</th>
                  <th className="px-3 py-2 text-right font-medium">P/L</th>
                  <th className="px-3 py-2 text-right font-medium">ROE</th>
                  <th className="px-3 py-2 text-right font-medium">DY</th>
                  <th className="px-3 py-2 text-right font-medium">DL/EBITDA</th>
                  <th className="px-3 py-2 text-right font-medium">Score</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border-subtle">
                {data!.items.map((r) => (
                  <tr key={r.ticker} className="hover:bg-surface-2/50">
                    <td className="px-3 py-2">
                      <Link href={`/empresas/${r.ticker}`} className="font-medium text-primary hover:underline">
                        {r.ticker}
                      </Link>
                    </td>
                    <td className="px-3 py-2 text-secondary">{r.name}</td>
                    <td className="tnum px-3 py-2 text-right">{fmtPrice(r.price)}</td>
                    <td className="tnum px-3 py-2 text-right">{fmtMetric(r.pl, "x")}</td>
                    <td className="tnum px-3 py-2 text-right">{fmtMetric(r.roe, "pct")}</td>
                    <td className="tnum px-3 py-2 text-right">{fmtMetric(r.dividend_yield, "pct")}</td>
                    <td className="tnum px-3 py-2 text-right">{fmtMetric(r.net_debt_ebitda, "ratio")}</td>
                    <td className="px-3 py-2 text-right">
                      <ScoreBadge score={r.fundamental_score} />
                    </td>
                  </tr>
                ))}
                {data!.items.length === 0 && (
                  <tr>
                    <td colSpan={8} className="px-3 py-6 text-center text-muted">
                      Nenhum ativo atende a todos os critérios.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </Card>
        </>
      )}
      <p className="text-[10px] text-muted">
        Ativos sem o indicador de um critério são excluídos daquele filtro. Fundamentos: Fundamentus.
      </p>
    </div>
  );
}
