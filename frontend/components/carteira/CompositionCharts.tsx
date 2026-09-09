"use client";

import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip, Treemap } from "recharts";

import { usePortfolioComposition } from "@/lib/hooks";
import { fmtCompact } from "@/lib/format";
import { Card } from "@/components/ui/primitives";
import { LoadingCard } from "@/components/ui/states";

const PALETTE = [
  "#3b82f6", "#22c55e", "#f59e0b", "#a855f7", "#38bdf8",
  "#ef4444", "#14b8a6", "#eab308", "#ec4899", "#64748b",
];

function TreeCell(props: {
  x?: number;
  y?: number;
  width?: number;
  height?: number;
  index?: number;
  name?: string;
  weight?: number;
}) {
  const { x = 0, y = 0, width = 0, height = 0, index = 0, name, weight } = props;
  const color = PALETTE[index % PALETTE.length];
  return (
    <g>
      <rect x={x} y={y} width={width} height={height} fill={color} fillOpacity={0.85} stroke="var(--bg-surface)" />
      {width > 44 && height > 24 && (
        <text x={x + 5} y={y + 15} fill="#fff" fontSize={11} fontWeight={600}>
          {name}
          {weight != null && width > 70 && (
            <tspan fontWeight={400} opacity={0.8}>
              {" "}
              {weight.toFixed(0)}%
            </tspan>
          )}
        </text>
      )}
    </g>
  );
}

export function CompositionCharts({ portfolioId }: { portfolioId: number }) {
  const { data, isLoading } = usePortfolioComposition(portfolioId);

  if (isLoading) return <LoadingCard rows={4} />;
  if (!data || data.by_asset.length === 0) return null;

  const treeData = data.by_asset.map((a) => ({ name: a.label, size: a.value, weight: a.weight }));

  return (
    <div className="grid gap-3 lg:grid-cols-2">
      <Card className="p-4">
        <p className="mb-3 text-[10px] font-semibold uppercase tracking-wider text-muted">
          Composição por ativo
        </p>
        <div className="h-56">
          <ResponsiveContainer width="100%" height="100%">
            <Treemap
              data={treeData}
              dataKey="size"
              content={<TreeCell />}
              isAnimationActive={false}
            >
              <Tooltip
                contentStyle={{
                  background: "var(--bg-surface)",
                  border: "1px solid var(--border-strong)",
                  borderRadius: 8,
                  fontSize: 12,
                }}
                formatter={(v: number) => [`R$ ${fmtCompact(v)}`, "Valor"]}
              />
            </Treemap>
          </ResponsiveContainer>
        </div>
      </Card>

      <Card className="p-4">
        <p className="mb-3 text-[10px] font-semibold uppercase tracking-wider text-muted">
          Composição por setor
        </p>
        <div className="flex items-center gap-4">
          <div className="h-52 w-52 shrink-0">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={data.by_sector}
                  dataKey="value"
                  nameKey="label"
                  innerRadius={44}
                  outerRadius={78}
                  paddingAngle={1}
                  stroke="var(--bg-surface)"
                >
                  {data.by_sector.map((_, i) => (
                    <Cell key={i} fill={PALETTE[i % PALETTE.length]} />
                  ))}
                </Pie>
                <Tooltip
                  contentStyle={{
                    background: "var(--bg-surface)",
                    border: "1px solid var(--border-strong)",
                    borderRadius: 8,
                    fontSize: 12,
                  }}
                  formatter={(v: number, n: string) => [`R$ ${fmtCompact(v)}`, n]}
                />
              </PieChart>
            </ResponsiveContainer>
          </div>
          <ul className="flex-1 space-y-1 text-[12px]">
            {data.by_sector.map((s, i) => (
              <li key={s.label} className="flex items-center justify-between gap-2">
                <span className="flex items-center gap-1.5 truncate text-secondary">
                  <span
                    className="inline-block h-2 w-2 shrink-0 rounded-full"
                    style={{ background: PALETTE[i % PALETTE.length] }}
                  />
                  {s.label}
                </span>
                <span className="tnum text-muted">{s.weight.toFixed(1)}%</span>
              </li>
            ))}
          </ul>
        </div>
      </Card>
    </div>
  );
}
