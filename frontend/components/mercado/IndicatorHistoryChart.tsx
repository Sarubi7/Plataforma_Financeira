"use client";

import { useMemo, useState } from "react";

import {
  Area,
  AreaChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { useIndicatorHistory } from "@/lib/hooks";
import { fmtDate } from "@/lib/format";
import { LoadingCard } from "@/components/ui/states";

const RANGES: { label: string; days: number }[] = [
  { label: "1M", days: 21 },
  { label: "6M", days: 126 },
  { label: "1A", days: 252 },
  { label: "5A", days: 1260 },
  { label: "Máx", days: 100000 },
];

export function IndicatorHistoryChart({ code, name }: { code: string; name: string }) {
  const [range, setRange] = useState(RANGES[2]);
  const { data, isLoading } = useIndicatorHistory(code, Math.min(range.days + 5, 6000));

  const points = useMemo(() => {
    if (!data) return [];
    return data.points.slice(-range.days);
  }, [data, range]);

  return (
    <div>
      <div className="mb-2 flex items-center justify-between">
        <span className="text-[13px] font-medium text-primary">{name}</span>
        <div className="flex gap-1">
          {RANGES.map((r) => (
            <button
              key={r.label}
              onClick={() => setRange(r)}
              className={`rounded px-1.5 py-0.5 text-[11px] ${
                r.label === range.label
                  ? "bg-surface-2 text-primary"
                  : "text-muted hover:text-secondary"
              }`}
            >
              {r.label}
            </button>
          ))}
        </div>
      </div>
      {isLoading ? (
        <LoadingCard rows={1} />
      ) : points.length < 2 ? (
        <p className="py-8 text-center text-[12px] text-muted">Sem histórico suficiente.</p>
      ) : (
        <div className="h-56">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={points} margin={{ top: 4, right: 8, bottom: 0, left: 0 }}>
              <defs>
                <linearGradient id={`g-${code}`} x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="var(--accent)" stopOpacity={0.35} />
                  <stop offset="100%" stopColor="var(--accent)" stopOpacity={0} />
                </linearGradient>
              </defs>
              <XAxis
                dataKey="ref_date"
                tick={{ fontSize: 10, fill: "var(--text-muted)" }}
                tickFormatter={(d) => fmtDate(d).slice(3)}
                minTickGap={40}
                axisLine={{ stroke: "var(--border-subtle)" }}
                tickLine={false}
              />
              <YAxis
                width={52}
                tick={{ fontSize: 10, fill: "var(--text-muted)" }}
                domain={["auto", "auto"]}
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
                formatter={(v: number) => [v.toLocaleString("pt-BR"), name]}
              />
              <Area
                type="monotone"
                dataKey="value"
                stroke="var(--accent)"
                strokeWidth={1.5}
                fill={`url(#g-${code})`}
              />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      )}
    </div>
  );
}
