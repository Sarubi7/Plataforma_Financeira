"use client";

import { useMemo, useState } from "react";

import {
  Bar,
  Cell,
  ComposedChart,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { fmtCompact, fmtDate, fmtPrice } from "@/lib/format";
import type { TechnicalPoint } from "@/lib/types";

type Row = TechnicalPoint & { hl: [number, number] };

function Candle(props: {
  x?: number;
  y?: number;
  width?: number;
  height?: number;
  payload?: Row;
}) {
  const { x = 0, y = 0, width = 0, height = 0, payload } = props;
  const o = payload?.open;
  const c = payload?.close;
  const hi = payload?.high;
  const lo = payload?.low;
  if (o == null || c == null || hi == null || lo == null) return null;
  const up = c >= o;
  const color = up ? "var(--pos)" : "var(--neg)";
  const span = hi - lo || 1;
  const yO = y + (height * (hi - o)) / span;
  const yC = y + (height * (hi - c)) / span;
  const cx = x + width / 2;
  const bodyTop = Math.min(yO, yC);
  const bodyH = Math.max(1, Math.abs(yC - yO));
  return (
    <g>
      <line x1={cx} y1={y} x2={cx} y2={y + height} stroke={color} strokeWidth={1} />
      <rect x={x + width * 0.18} y={bodyTop} width={Math.max(1, width * 0.64)} height={bodyH} fill={color} />
    </g>
  );
}

const MAS = [
  { key: "sma20", label: "MM20", color: "var(--accent)" },
  { key: "sma50", label: "MM50", color: "var(--warn)" },
  { key: "sma200", label: "MM200", color: "var(--info)" },
] as const;

export function PriceChart({ points, ticker }: { points: TechnicalPoint[]; ticker: string }) {
  const [mode, setMode] = useState<"candle" | "linha">("candle");

  const rows: Row[] = useMemo(
    () =>
      points
        .filter((p) => p.close != null)
        .map((p) => ({
          ...p,
          hl: [p.low ?? p.close, p.high ?? p.close] as [number, number],
        })),
    [points],
  );

  const maxVol = Math.max(...rows.map((r) => r.volume ?? 0), 1);

  return (
    <div>
      <div className="mb-2 flex items-center justify-between">
        <div className="flex gap-3 text-[11px]">
          {MAS.map((m) => (
            <span key={m.key} className="flex items-center gap-1 text-secondary">
              <span className="inline-block h-0.5 w-4" style={{ background: m.color }} />
              {m.label}
            </span>
          ))}
        </div>
        <div className="flex gap-1">
          {(["candle", "linha"] as const).map((m) => (
            <button
              key={m}
              onClick={() => setMode(m)}
              className={`rounded px-1.5 py-0.5 text-[11px] ${
                m === mode ? "bg-surface-2 text-primary" : "text-muted hover:text-secondary"
              }`}
            >
              {m === "candle" ? "Candles" : "Linha"}
            </button>
          ))}
        </div>
      </div>

      <div className="h-[300px]">
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={rows} margin={{ top: 4, right: 4, bottom: 0, left: 4 }} syncId="tec">
            <XAxis
              dataKey="d"
              tick={{ fontSize: 10, fill: "var(--text-muted)" }}
              tickFormatter={(d) => fmtDate(d).slice(3)}
              minTickGap={44}
              axisLine={{ stroke: "var(--border-subtle)" }}
              tickLine={false}
            />
            <YAxis
              yAxisId="price"
              width={54}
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
              formatter={(v: number, name: string) => [
                name === "Volume" ? fmtCompact(v) : fmtPrice(v),
                name,
              ]}
            />
            {mode === "candle" ? (
              <Bar yAxisId="price" dataKey="hl" shape={<Candle />} isAnimationActive={false} name={ticker} />
            ) : (
              <Line
                yAxisId="price"
                dataKey="close"
                name={ticker}
                stroke="var(--text-primary)"
                strokeWidth={1.4}
                dot={false}
              />
            )}
            {MAS.map((m) => (
              <Line
                key={m.key}
                yAxisId="price"
                dataKey={m.key}
                name={m.label}
                stroke={m.color}
                strokeWidth={1}
                dot={false}
                connectNulls
              />
            ))}
          </ComposedChart>
        </ResponsiveContainer>
      </div>

      <div className="h-16">
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={rows} margin={{ top: 2, right: 4, bottom: 0, left: 4 }} syncId="tec">
            <XAxis dataKey="d" hide />
            <YAxis domain={[0, maxVol]} hide />
            <Tooltip
              contentStyle={{
                background: "var(--bg-surface)",
                border: "1px solid var(--border-strong)",
                borderRadius: 8,
                fontSize: 11,
              }}
              labelFormatter={(d) => fmtDate(String(d))}
              formatter={(v: number) => [fmtCompact(v), "Volume"]}
            />
            <Bar dataKey="volume" name="Volume" isAnimationActive={false}>
              {rows.map((r, i) => (
                <Cell
                  key={i}
                  fill={r.close >= (r.open ?? r.close) ? "var(--pos)" : "var(--neg)"}
                  opacity={0.35}
                />
              ))}
            </Bar>
          </ComposedChart>
        </ResponsiveContainer>
      </div>
      <p className="text-center text-[10px] text-muted">Volume</p>
    </div>
  );
}
