"use client";

import { useState } from "react";

import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { useCompanyHistory } from "@/lib/hooks";
import { fmtCompact } from "@/lib/format";
import { Card } from "@/components/ui/primitives";

const SERIES = [
  { key: "revenue", label: "Receita líquida", color: "var(--accent)" },
  { key: "ebitda", label: "EBITDA", color: "var(--info)" },
  { key: "net_income", label: "Lucro líquido", color: "var(--pos)" },
] as const;

export function FinancialHistoryChart({ ticker }: { ticker: string }) {
  const { data, isLoading, isError } = useCompanyHistory(ticker);
  const [metric, setMetric] = useState<(typeof SERIES)[number]["key"]>("revenue");

  if (isLoading) return <div className="skeleton h-64 rounded-[var(--radius-card)]" />;
  if (isError || !data || data.periods.length === 0) {
    return (
      <Card className="p-4 text-[12px] text-muted">
        Histórico financeiro (CVM) ainda não disponível para {ticker}. Chega quando o parser das
        demonstrações cobrir a empresa.
      </Card>
    );
  }

  const rows = data.periods.map((p) => ({
    ano: p.fiscal_year,
    revenue: p.revenue,
    ebitda: p.ebitda,
    net_income: p.net_income,
  }));
  const sel = SERIES.find((s) => s.key === metric)!;

  return (
    <Card className="p-4">
      <div className="mb-3 flex items-center justify-between">
        <p className="text-[10px] font-semibold uppercase tracking-wider text-muted">
          Evolução histórica · demonstrações anuais (CVM)
        </p>
        <div className="flex gap-1">
          {SERIES.map((s) => (
            <button
              key={s.key}
              onClick={() => setMetric(s.key)}
              className={`rounded px-1.5 py-0.5 text-[11px] ${
                s.key === metric ? "bg-surface-2 text-primary" : "text-muted hover:text-secondary"
              }`}
            >
              {s.label}
            </button>
          ))}
        </div>
      </div>
      <div className="h-64">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={rows} margin={{ top: 4, right: 8, bottom: 0, left: 4 }}>
            <CartesianGrid stroke="var(--border-subtle)" vertical={false} />
            <XAxis
              dataKey="ano"
              tick={{ fontSize: 11, fill: "var(--text-muted)" }}
              axisLine={{ stroke: "var(--border-subtle)" }}
              tickLine={false}
            />
            <YAxis
              width={56}
              tick={{ fontSize: 10, fill: "var(--text-muted)" }}
              tickFormatter={(v) => fmtCompact(v)}
              axisLine={false}
              tickLine={false}
            />
            <Tooltip
              cursor={{ fill: "var(--bg-surface-2)", opacity: 0.4 }}
              contentStyle={{
                background: "var(--bg-surface)",
                border: "1px solid var(--border-strong)",
                borderRadius: 8,
                fontSize: 12,
              }}
              formatter={(v: number) => [`R$ ${fmtCompact(v)}`, sel.label]}
            />
            <Bar dataKey={metric} name={sel.label} radius={[3, 3, 0, 0]}>
              {rows.map((r, i) => (
                <Cell key={i} fill={(r[metric] ?? 0) < 0 ? "var(--neg)" : sel.color} opacity={0.85} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
      <p className="mt-2 text-[10px] text-muted">
        {data.note} Fonte: {data.source.name}
        {data.methodology_version ? ` · metodologia ${data.methodology_version}` : ""}
      </p>
    </Card>
  );
}
