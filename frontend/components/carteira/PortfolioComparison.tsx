"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useState } from "react";

import { clsx } from "clsx";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { usePortfolioCompare, usePortfolios } from "@/lib/hooks";
import { fmtDate, fmtNumber, fmtPrice } from "@/lib/format";
import type { CompareItem } from "@/lib/types";
import { Card } from "@/components/ui/primitives";
import { EmptyState, ErrorState, LoadingCard } from "@/components/ui/states";

const COLORS = ["#3b82f6", "#22c55e", "#a855f7", "#14b8a6", "#ec4899", "#f97316"];
const WINDOWS = [
  { v: 63, label: "3 meses" },
  { v: 126, label: "6 meses" },
  { v: 252, label: "1 ano" },
  { v: 504, label: "2 anos" },
];

const pct = (v: number | null | undefined, d = 1) => (v == null ? "—" : `${fmtNumber(v, d)}%`);

type Row = {
  label: string;
  hint?: string;
  get: (i: CompareItem) => number | null;
  fmt: (v: number | null, i: CompareItem) => string;
  better?: "high" | "low"; // sem `better` = neutro (não destaca)
};

const ROWS: { group: string; rows: Row[] }[] = [
  {
    group: "Resultado",
    rows: [
      { label: "Valor atual", get: (i) => i.total_value, fmt: (v) => fmtPrice(v) },
      {
        label: "Resultado sobre o custo",
        hint: "Valor atual vs preço médio informado nas posições.",
        get: (i) => i.result_pct,
        fmt: (v) => (v == null ? "—" : `${v > 0 ? "+" : ""}${fmtNumber(v, 1)}%`),
        better: "high",
      },
      {
        label: "Retorno no período (hipotético)",
        hint: "Mantém as posições atuais na janela, base 100 na data inicial comum.",
        get: (i) => i.period_return_pct,
        fmt: (v) => (v == null ? "—" : `${v > 0 ? "+" : ""}${fmtNumber(v, 1)}%`),
        better: "high",
      },
      {
        label: "Retorno anualizado",
        get: (i) => i.return_annual_pct,
        fmt: (v) => pct(v),
        better: "high",
      },
    ],
  },
  {
    group: "Risco",
    rows: [
      {
        label: "Volatilidade anual",
        get: (i) => i.volatility_annual_pct,
        fmt: (v) => pct(v),
        better: "low",
      },
      {
        label: "Índice de Sharpe",
        hint: "(retorno anualizado − CDI) / volatilidade anual.",
        get: (i) => i.sharpe,
        fmt: (v) => (v == null ? "—" : fmtNumber(v, 2)),
        better: "high",
      },
      { label: "Beta vs IBOV", get: (i) => i.beta, fmt: (v) => (v == null ? "—" : fmtNumber(v, 2)) },
      {
        label: "Máx. drawdown",
        hint: "Maior queda do pico ao vale na janela.",
        get: (i) => i.max_drawdown_pct,
        fmt: (v) => pct(v),
        better: "high",
      },
      {
        label: "Risk Score (0–100)",
        hint: "Maior = mais arriscado (volatilidade, drawdown, concentração, endividamento).",
        get: (i) => i.risk_score,
        fmt: (v, i) => (v == null ? "—" : `${fmtNumber(v, 0)} · ${i.risk_band ?? ""}`),
        better: "low",
      },
    ],
  },
  {
    group: "Composição",
    rows: [
      { label: "Nº de ativos", get: (i) => i.n_assets, fmt: (v) => (v == null ? "—" : String(v)) },
      {
        label: "Nº de setores",
        get: (i) => i.n_sectors,
        fmt: (v) => (v == null ? "—" : String(v)),
        better: "high",
      },
      {
        label: "Top-3 (concentração)",
        get: (i) => i.top3_concentration_pct,
        fmt: (v) => pct(v),
        better: "low",
      },
      {
        label: "HHI",
        hint: "Σ peso² — 1 = tudo num ativo; quanto menor, mais diversificada.",
        get: (i) => i.hhi,
        fmt: (v) => (v == null ? "—" : fmtNumber(v, 3)),
        better: "low",
      },
      {
        label: "Correlação média entre ativos",
        get: (i) => i.avg_correlation,
        fmt: (v) => (v == null ? "—" : fmtNumber(v, 2)),
        better: "low",
      },
      {
        label: "Diversificação (0–100)",
        get: (i) => i.diversification_score,
        fmt: (v) => (v == null ? "—" : fmtNumber(v, 0)),
        better: "high",
      },
    ],
  },
];

function bestIds(items: CompareItem[], row: Row): Set<number> {
  if (!row.better) return new Set();
  const vals = items
    .filter((i) => i.data_sufficient || row.label === "Valor atual")
    .map((i) => ({ id: i.id, v: row.get(i) }))
    .filter((x): x is { id: number; v: number } => x.v != null);
  if (vals.length < 2) return new Set();
  const target = (row.better === "high" ? Math.max : Math.min)(...vals.map((x) => x.v));
  const winners = vals.filter((x) => x.v === target);
  return winners.length === vals.length ? new Set() : new Set(winners.map((x) => x.id));
}

export function PortfolioComparison() {
  const { data: portfolios, isLoading: loadingList } = usePortfolios();
  const searchParams = useSearchParams();
  const [sel, setSel] = useState<number[] | null>(() => {
    const raw = searchParams.get("ids");
    if (!raw) return null;
    const parsed = raw
      .split(",")
      .map((x) => Number(x.trim()))
      .filter((x) => Number.isInteger(x) && x > 0);
    return parsed.length >= 2 ? parsed : null;
  });
  const [window, setWindow] = useState(252);

  const ids = sel ?? portfolios?.slice(0, 2).map((p) => p.id) ?? [];
  const { data, isLoading, isError, error, refetch } = usePortfolioCompare(ids, window);

  if (loadingList) return <LoadingCard rows={4} />;
  if (!portfolios || portfolios.length < 2)
    return (
      <Card>
        <EmptyState message="Você precisa de pelo menos 2 carteiras para comparar." />
        <p className="pb-4 text-center text-[12px] text-muted">
          Crie outra em{" "}
          <Link href="/carteira" className="text-accent hover:underline">
            Minha Carteira
          </Link>{" "}
          — ou gere uma a partir da{" "}
          <Link href="/carteiras-modelo" className="text-accent hover:underline">
            Carteira Quantitativa
          </Link>
          .
        </p>
      </Card>
    );

  const toggle = (id: number) => {
    const cur = ids;
    setSel(cur.includes(id) ? cur.filter((x) => x !== id) : cur.length >= 6 ? cur : [...cur, id]);
  };
  const colorOf = (id: number) => COLORS[Math.max(0, ids.indexOf(id)) % COLORS.length];

  return (
    <div className="space-y-4">
      <Card className="space-y-3 p-4">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <p className="mb-1.5 text-[10px] uppercase text-muted">
              Carteiras ({ids.length}/6) — escolha de 2 a 6
            </p>
            <div className="flex flex-wrap gap-1.5">
              {portfolios.map((p) => {
                const on = ids.includes(p.id);
                return (
                  <button
                    key={p.id}
                    onClick={() => toggle(p.id)}
                    className={clsx(
                      "flex items-center gap-1.5 rounded-md border px-2.5 py-1 text-[12px] transition-colors",
                      on
                        ? "border-border-strong bg-surface-2 text-primary"
                        : "border-border-subtle text-muted hover:text-secondary",
                    )}
                  >
                    <span
                      className="h-2 w-2 rounded-full"
                      style={{ background: on ? colorOf(p.id) : "var(--border-strong)" }}
                    />
                    {p.name}
                    {p.is_model_benchmark && (
                      <span className="rounded bg-surface-2 px-1 py-0.5 text-[9px] uppercase text-muted">
                        modelo
                      </span>
                    )}
                    {p.is_external_reference && (
                      <span className="rounded bg-surface-2 px-1 py-0.5 text-[9px] uppercase text-muted">
                        consultor
                      </span>
                    )}
                    <span className="text-[10px] text-muted">{p.n_assets} ativos</span>
                  </button>
                );
              })}
            </div>
          </div>
          <label className="flex flex-col gap-1">
            <span className="text-[10px] uppercase text-muted">Janela</span>
            <select
              value={window}
              onChange={(e) => setWindow(Number(e.target.value))}
              className="rounded-md border border-border-subtle bg-inset px-3 py-1.5 text-[13px]"
            >
              {WINDOWS.map((w) => (
                <option key={w.v} value={w.v}>
                  {w.label}
                </option>
              ))}
            </select>
          </label>
        </div>
      </Card>

      <div className="rounded-[var(--radius-card)] border border-[var(--warn-bg)] bg-[var(--warn-bg)] px-4 py-2.5 text-[12px] leading-relaxed text-warn">
        <strong>Leitura com cuidado.</strong> Risco e retorno usam os <strong>pesos atuais</strong>{" "}
        de cada carteira aplicados ao passado — não é a rentabilidade que você teve (aportes,
        retiradas, custos e impostos ficam de fora). Carteiras montadas a partir do próprio
        histórico (como a Quantitativa) tendem a ir bem nele: é viés de amostra, não promessa de
        resultado futuro. Conteúdo informacional, não recomendação.
      </div>

      {ids.length < 2 ? (
        <Card>
          <EmptyState message="Selecione ao menos 2 carteiras." />
        </Card>
      ) : isLoading ? (
        <LoadingCard rows={6} />
      ) : isError || !data ? (
        <Card>
          <ErrorState error={error} onRetry={() => refetch()} />
        </Card>
      ) : (
        <Result data={data} colorOf={colorOf} />
      )}
    </div>
  );
}

function Result({
  data,
  colorOf,
}: {
  data: NonNullable<ReturnType<typeof usePortfolioCompare>["data"]>;
  colorOf: (id: number) => string;
}) {
  const items = data.items;
  const scatter = items.filter(
    (i) => i.volatility_annual_pct != null && i.return_annual_pct != null,
  );

  return (
    <>
      <p className="text-[11px] text-muted">
        Janela de risco: {data.window} pregões
        {data.as_of && ` até ${fmtDate(data.as_of)}`}
        {data.common_start && ` · séries comparadas a partir de ${fmtDate(data.common_start)}`}
        {data.windows_differ &&
          " · atenção: alguma carteira tem ativo com histórico curto e usou uma janela menor (veja “Janela usada”)."}
      </p>

      <Card className="overflow-x-auto p-4">
        <table className="w-full min-w-[560px] text-[13px]">
          <thead>
            <tr className="border-b border-border-subtle">
              <th className="py-2 text-left text-[11px] font-medium uppercase text-muted">
                Métrica
              </th>
              {items.map((i) => (
                <th key={i.id} className="px-2 py-2 text-right">
                  <Link
                    href={`/carteira/${i.id}`}
                    className="inline-flex items-center gap-1.5 font-semibold text-primary hover:underline"
                  >
                    <span
                      className="h-2 w-2 rounded-full"
                      style={{ background: colorOf(i.id) }}
                    />
                    {i.name}
                  </Link>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {ROWS.map((g) => (
              <GroupRows key={g.group} group={g.group} rows={g.rows} items={items} />
            ))}
            <tr className="border-t border-border-subtle/60">
              <td className="py-1.5 text-[12px] text-muted">Janela usada</td>
              {items.map((i) => (
                <td key={i.id} className="tnum px-2 py-1.5 text-right text-[12px] text-muted">
                  {i.window_days ? `${i.window_days} pregões` : "—"}
                </td>
              ))}
            </tr>
            <tr className="border-t border-border-subtle/60">
              <td className="py-1.5 align-top text-[12px] text-muted">Maiores posições</td>
              {items.map((i) => (
                <td key={i.id} className="px-2 py-1.5 text-right align-top text-[11px] text-secondary">
                  {i.top_holdings.map((h) => (
                    <div key={h.ticker} className="tnum">
                      {h.ticker} <span className="text-muted">{fmtNumber(h.weight_pct, 1)}%</span>
                    </div>
                  ))}
                </td>
              ))}
            </tr>
            {items.some((i) => !i.data_sufficient) && (
              <tr className="border-t border-border-subtle/60">
                <td className="py-1.5 align-top text-[12px] text-muted">Avisos</td>
                {items.map((i) => (
                  <td key={i.id} className="px-2 py-1.5 text-right align-top text-[11px] text-warn">
                    {i.note ?? ""}
                  </td>
                ))}
              </tr>
            )}
          </tbody>
        </table>
        <p className="mt-2 text-[10px] text-muted">
          Destaque verde = melhor valor da linha entre as carteiras (onde “melhor” faz sentido).
          Passe o mouse no nome da métrica para ver a definição.
        </p>
      </Card>

      {data.series.length > 2 && (
        <Card className="p-4">
          <p className="mb-2 text-[10px] font-semibold uppercase tracking-wider text-muted">
            Desempenho hipotético — base 100 em {fmtDate(data.common_start)}
          </p>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data.series} margin={{ top: 6, right: 8, bottom: 0, left: 0 }}>
                <CartesianGrid stroke="var(--border-subtle)" vertical={false} />
                <XAxis
                  dataKey="date"
                  tick={{ fontSize: 10, fill: "var(--text-muted)" }}
                  tickFormatter={(d) => fmtDate(d).slice(3)}
                  minTickGap={48}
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
                />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                {items
                  .filter((i) => i.data_sufficient || i.period_return_pct != null)
                  .map((i) => (
                    <Line
                      key={i.id}
                      dataKey={`p${i.id}`}
                      name={i.name}
                      stroke={colorOf(i.id)}
                      dot={false}
                      strokeWidth={1.8}
                      connectNulls
                    />
                  ))}
                <Line dataKey="ibov" name="IBOV" stroke="#94a3b8" strokeDasharray="4 3" dot={false} strokeWidth={1.3} connectNulls />
                <Line dataKey="cdi" name="CDI" stroke="#eab308" strokeDasharray="4 3" dot={false} strokeWidth={1.3} connectNulls />
              </LineChart>
            </ResponsiveContainer>
          </div>
          <p className="mt-1 text-[11px] text-muted">
            No período: IBOV {pct(data.benchmarks.ibov_pct)} · CDI {pct(data.benchmarks.cdi_pct)}
          </p>
        </Card>
      )}

      <div className="grid gap-3 lg:grid-cols-2">
        {scatter.length >= 2 && (
          <Card className="p-4">
            <p className="mb-2 text-[10px] font-semibold uppercase tracking-wider text-muted">
              Risco × retorno (anualizados)
            </p>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <ScatterChart margin={{ top: 8, right: 12, bottom: 16, left: 0 }}>
                  <CartesianGrid stroke="var(--border-subtle)" />
                  <XAxis
                    type="number"
                    dataKey="x"
                    name="Volatilidade"
                    unit="%"
                    domain={["dataMin - 2", "dataMax + 2"]}
                    tick={{ fontSize: 10, fill: "var(--text-muted)" }}
                    label={{ value: "Volatilidade anual →", position: "bottom", fontSize: 10, fill: "var(--text-muted)" }}
                  />
                  <YAxis
                    type="number"
                    dataKey="y"
                    name="Retorno"
                    unit="%"
                    width={44}
                    domain={["dataMin - 3", "dataMax + 3"]}
                    tick={{ fontSize: 10, fill: "var(--text-muted)" }}
                  />
                  <Tooltip
                    contentStyle={{
                      background: "var(--bg-surface)",
                      border: "1px solid var(--border-strong)",
                      borderRadius: 8,
                      fontSize: 12,
                    }}
                    formatter={(v: number) => `${fmtNumber(v, 1)}%`}
                  />
                  <Legend wrapperStyle={{ fontSize: 11 }} />
                  {scatter.map((i) => (
                    <Scatter
                      key={i.id}
                      name={i.name}
                      data={[{ x: i.volatility_annual_pct, y: i.return_annual_pct }]}
                      fill={colorOf(i.id)}
                    />
                  ))}
                </ScatterChart>
              </ResponsiveContainer>
            </div>
            <p className="text-[11px] text-muted">
              Mais alto e mais à esquerda = mais retorno para menos risco.
            </p>
          </Card>
        )}

        <Card className="space-y-4 p-4">
          <MatrixTable
            title="Sobreposição de composição (% do patrimônio em ativos comuns)"
            ids={data.overlap.ids}
            matrix={data.overlap.matrix}
            items={items}
            colorOf={colorOf}
            fmt={(v) => `${fmtNumber(v, 0)}%`}
          />
          {data.correlation.ids.length >= 2 && (
            <MatrixTable
              title="Correlação entre os retornos diários das carteiras"
              ids={data.correlation.ids}
              matrix={data.correlation.matrix}
              items={items}
              colorOf={colorOf}
              fmt={(v) => fmtNumber(v, 2)}
            />
          )}
          <p className="text-[11px] text-muted">
            Sobreposição alta e correlação perto de 1 = as carteiras se movem juntas (pouca
            diversificação entre elas).
          </p>
        </Card>
      </div>

      <p className="text-[10px] leading-relaxed text-muted">{data.methodology}</p>
    </>
  );
}

function GroupRows({
  group,
  rows,
  items,
}: {
  group: string;
  rows: Row[];
  items: CompareItem[];
}) {
  return (
    <>
      <tr>
        <td
          colSpan={items.length + 1}
          className="pt-3 text-[10px] font-semibold uppercase tracking-wider text-muted"
        >
          {group}
        </td>
      </tr>
      {rows.map((r) => {
        const win = bestIds(items, r);
        return (
          <tr key={r.label} className="border-t border-border-subtle/60">
            <td className="py-1.5 text-[12px] text-secondary" title={r.hint}>
              {r.label}
              {r.hint && <span className="ml-1 text-muted">ⓘ</span>}
            </td>
            {items.map((i) => {
              const v = r.get(i);
              const dim = !i.data_sufficient && r.label !== "Valor atual" && r.label !== "Nº de ativos";
              return (
                <td
                  key={i.id}
                  className={clsx(
                    "tnum px-2 py-1.5 text-right",
                    win.has(i.id) ? "font-semibold text-pos" : dim ? "text-muted" : "text-primary",
                  )}
                >
                  {r.fmt(v, i)}
                </td>
              );
            })}
          </tr>
        );
      })}
    </>
  );
}

function MatrixTable({
  title,
  ids,
  matrix,
  items,
  colorOf,
  fmt,
}: {
  title: string;
  ids: number[];
  matrix: number[][];
  items: CompareItem[];
  colorOf: (id: number) => string;
  fmt: (v: number) => string;
}) {
  const name = (id: number) => items.find((i) => i.id === id)?.name ?? String(id);
  return (
    <div className="overflow-x-auto">
      <p className="mb-1 text-[10px] font-semibold uppercase tracking-wider text-muted">{title}</p>
      <table className="text-[12px]">
        <thead>
          <tr>
            <th />
            {ids.map((id) => (
              <th key={id} className="max-w-[96px] truncate px-2 py-1 text-right font-medium text-secondary">
                <span className="mr-1 inline-block h-1.5 w-1.5 rounded-full" style={{ background: colorOf(id) }} />
                {name(id)}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {ids.map((a, r) => (
            <tr key={a} className="border-t border-border-subtle/50">
              <td className="max-w-[120px] truncate py-1 pr-2 text-secondary">{name(a)}</td>
              {ids.map((b, c) => (
                <td
                  key={b}
                  className={clsx("tnum px-2 py-1 text-right", r === c ? "text-muted" : "text-primary")}
                >
                  {fmt(matrix[r][c])}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
