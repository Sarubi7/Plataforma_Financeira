"use client";

import { useState } from "react";

import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { usePortfolioPerformance } from "@/lib/hooks";
import { fmtDate } from "@/lib/format";
import { Card } from "@/components/ui/primitives";
import { EmptyState, LoadingCard } from "@/components/ui/states";

const PERIODS = ["1M", "3M", "6M", "1Y", "YTD", "MAX"];

export function PerformanceChart({ portfolioId }: { portfolioId: number }) {
  const [period, setPeriod] = useState("6M");
  const { data, isLoading } = usePortfolioPerformance(portfolioId, period);

  const last = data?.points.at(-1);

  return (
    <Card className="p-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="text-[10px] font-semibold uppercase tracking-wider text-muted">
            Evolução da carteira
          </p>
          {last && (
            <p className="tnum text-[12px] text-secondary">
              carteira {(last.portfolio - 100).toFixed(1)}% ·{" "}
              <span className="text-muted">IBOV {last.ibov != null ? (last.ibov - 100).toFixed(1) : "—"}%</span> ·{" "}
              <span className="text-muted">CDI {last.cdi != null ? (last.cdi - 100).toFixed(1) : "—"}%</span>
            </p>
          )}
        </div>
        <div className="flex gap-1">
          {PERIODS.map((p) => (
            <button
              key={p}
              onClick={() => setPeriod(p)}
              className={`rounded px-1.5 py-0.5 text-[11px] ${
                p === period ? "bg-surface-2 text-primary" : "text-muted hover:text-secondary"
              }`}
            >
              {p}
            </button>
          ))}
        </div>
      </div>

      {isLoading ? (
        <LoadingCard rows={2} />
      ) : !data || data.points.length < 2 ? (
        <EmptyState message={data?.note ?? "Sem histórico de preços suficiente para o período."} />
      ) : (
        <>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data.points} margin={{ top: 4, right: 6, bottom: 0, left: 0 }}>
                <CartesianGrid stroke="var(--border-subtle)" vertical={false} />
                <XAxis
                  dataKey="date"
                  tick={{ fontSize: 10, fill: "var(--text-muted)" }}
                  tickFormatter={(d) => fmtDate(d).slice(3)}
                  minTickGap={44}
                  axisLine={{ stroke: "var(--border-subtle)" }}
                  tickLine={false}
                />
                <YAxis
                  width={44}
                  domain={["auto", "auto"]}
                  tick={{ fontSize: 10, fill: "var(--text-muted)" }}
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
                  formatter={(v: number, n: string) => [`${(v - 100).toFixed(2)}%`, n]}
                />
                <Line dataKey="portfolio" name="Carteira" stroke="var(--accent)" strokeWidth={1.6} dot={false} />
                <Line dataKey="ibov" name="IBOV" stroke="var(--text-secondary)" strokeWidth={1} dot={false} connectNulls />
                <Line dataKey="cdi" name="CDI" stroke="var(--warn)" strokeWidth={1} strokeDasharray="4 3" dot={false} connectNulls />
              </LineChart>
            </ResponsiveContainer>
          </div>
          <p className="mt-2 text-[10px] text-muted">{data.methodology}</p>
        </>
      )}
    </Card>
  );
}
