"use client";

import {
  Bar,
  Cell,
  ComposedChart,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { fmtDate } from "@/lib/format";
import type { TechnicalPoint } from "@/lib/types";

const tip = {
  background: "var(--bg-surface)",
  border: "1px solid var(--border-strong)",
  borderRadius: 8,
  fontSize: 11,
};

export function IndicatorPanels({ points }: { points: TechnicalPoint[] }) {
  const rows = points.filter((p) => p.close != null);

  return (
    <div className="space-y-4">
      <div>
        <p className="mb-1 text-[10px] font-semibold uppercase tracking-wider text-muted">
          RSI (14)
        </p>
        <div className="h-24">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={rows} margin={{ top: 2, right: 4, bottom: 0, left: 4 }} syncId="tec">
              <XAxis dataKey="d" hide />
              <YAxis domain={[0, 100]} width={28} tick={{ fontSize: 9, fill: "var(--text-muted)" }} axisLine={false} tickLine={false} ticks={[30, 50, 70]} />
              <ReferenceLine y={70} stroke="var(--neg)" strokeDasharray="3 3" opacity={0.5} />
              <ReferenceLine y={30} stroke="var(--pos)" strokeDasharray="3 3" opacity={0.5} />
              <Tooltip contentStyle={tip} labelFormatter={(d) => fmtDate(String(d))} formatter={(v: number) => [v.toFixed(0), "RSI"]} />
              <Line dataKey="rsi" stroke="var(--info)" strokeWidth={1.3} dot={false} connectNulls />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div>
        <p className="mb-1 text-[10px] font-semibold uppercase tracking-wider text-muted">
          MACD (12, 26, 9)
        </p>
        <div className="h-28">
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={rows} margin={{ top: 2, right: 4, bottom: 0, left: 4 }} syncId="tec">
              <XAxis
                dataKey="d"
                tick={{ fontSize: 9, fill: "var(--text-muted)" }}
                tickFormatter={(d) => fmtDate(d).slice(3)}
                minTickGap={44}
                axisLine={{ stroke: "var(--border-subtle)" }}
                tickLine={false}
              />
              <YAxis width={28} tick={{ fontSize: 9, fill: "var(--text-muted)" }} axisLine={false} tickLine={false} />
              <ReferenceLine y={0} stroke="var(--border-strong)" />
              <Tooltip contentStyle={tip} labelFormatter={(d) => fmtDate(String(d))} />
              <Bar dataKey="macd_hist" name="Histograma" isAnimationActive={false}>
                {rows.map((r, i) => (
                  <Cell key={i} fill={(r.macd_hist ?? 0) >= 0 ? "var(--pos)" : "var(--neg)"} opacity={0.5} />
                ))}
              </Bar>
              <Line dataKey="macd" name="MACD" stroke="var(--accent)" strokeWidth={1.2} dot={false} connectNulls />
              <Line dataKey="macd_signal" name="Sinal" stroke="var(--warn)" strokeWidth={1} dot={false} connectNulls />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
}
