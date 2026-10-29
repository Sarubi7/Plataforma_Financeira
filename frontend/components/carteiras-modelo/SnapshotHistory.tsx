"use client";

import { useState } from "react";

import { clsx } from "clsx";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { useSnapshot, useSnapshotCompare, useSnapshots } from "@/lib/hooks";
import { fmtDate, fmtNumber } from "@/lib/format";
import type { SnapshotPerformance, SnapshotSummary } from "@/lib/types";
import { Card, Tag } from "@/components/ui/primitives";
import { EmptyState, ErrorState, LoadingCard } from "@/components/ui/states";

const pct = (v: number | null | undefined, d = 2) => (v == null ? "—" : `${fmtNumber(v, d)}%`);
const signed = (v: number | null | undefined, d = 2, unit = "") =>
  v == null ? "—" : `${v > 0 ? "+" : ""}${fmtNumber(v, d)}${unit}`;
const tone = (v: number | null | undefined) =>
  v == null || v === 0 ? "text-secondary" : v > 0 ? "text-pos" : "text-neg";

export function SnapshotHistory() {
  const { data, isLoading, isError, error, refetch } = useSnapshots();
  const [picked, setPicked] = useState<number[]>([]); // até 2 ids para comparar
  const [open, setOpen] = useState<number | null>(null);

  if (isLoading) return <LoadingCard rows={5} />;
  if (isError) return <ErrorState error={error} onRetry={() => refetch()} />;
  if (!data || data.length === 0)
    return (
      <Card>
        <EmptyState message="Nenhuma carteira registrada ainda. Use “Registrar no histórico” na aba Carteira atual — ou atualize os dados: cada atualização registra a carteira do dia automaticamente." />
      </Card>
    );

  const toggle = (id: number) =>
    setPicked((p) => (p.includes(id) ? p.filter((x) => x !== id) : [...p.slice(-1), id]));
  const series = [...data].reverse(); // cronológico p/ o gráfico

  return (
    <div className="space-y-4">
      <div className="rounded-[var(--radius-card)] border border-[var(--warn-bg)] bg-[var(--warn-bg)] px-4 py-2.5 text-[12px] leading-relaxed text-warn">
        <strong>Desempenho hipotético.</strong> “Desde então” mantém os pesos de cada registro
        (compra e segura, sem rebalancear, custos ou impostos) até o último preço disponível —
        mostra como a recomendação do modelo evoluiu, não a rentabilidade de alguém. Os registros
        são imutáveis: nunca são alterados nem apagados.
      </div>

      {series.length >= 2 && (
        <Card className="p-4">
          <p className="mb-2 text-[10px] font-semibold uppercase tracking-wider text-muted">
            Evolução das métricas esperadas ao longo dos registros
          </p>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart
                data={series.map((s) => ({
                  date: s.as_of,
                  ret: s.expected_return_pct,
                  vol: s.expected_volatility_pct,
                  sharpe: s.expected_sharpe,
                }))}
                margin={{ top: 6, right: 8, bottom: 0, left: 0 }}
              >
                <CartesianGrid stroke="var(--border-subtle)" vertical={false} />
                <XAxis
                  dataKey="date"
                  tick={{ fontSize: 10, fill: "var(--text-muted)" }}
                  tickFormatter={(d) => fmtDate(d).slice(0, 5)}
                  axisLine={{ stroke: "var(--border-subtle)" }}
                  tickLine={false}
                  minTickGap={30}
                />
                <YAxis
                  yAxisId="l"
                  width={40}
                  tick={{ fontSize: 10, fill: "var(--text-muted)" }}
                  tickFormatter={(v) => `${v}%`}
                  axisLine={false}
                  tickLine={false}
                />
                <YAxis
                  yAxisId="r"
                  orientation="right"
                  width={36}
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
                <Line yAxisId="l" dataKey="ret" name="Retorno esp. (%)" stroke="var(--pos)" dot={false} strokeWidth={1.6} />
                <Line yAxisId="l" dataKey="vol" name="Volatilidade (%)" stroke="var(--neg)" dot={false} strokeWidth={1.6} />
                <Line yAxisId="r" dataKey="sharpe" name="Sharpe" stroke="var(--accent)" dot={false} strokeWidth={1.6} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Card>
      )}

      <Card className="p-4">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <p className="text-[10px] font-semibold uppercase tracking-wider text-muted">
            Registros ({data.length}) — marque 2 para comparar
          </p>
          {picked.length > 0 && (
            <button onClick={() => setPicked([])} className="text-[11px] text-accent hover:underline">
              limpar seleção
            </button>
          )}
        </div>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[820px] text-[13px]">
            <thead className="text-[11px] uppercase tracking-wide text-muted">
              <tr className="border-b border-border-subtle">
                <th className="w-8 py-2" />
                <th className="py-2 text-left font-medium">Data</th>
                <th className="py-2 text-left font-medium">Maiores pesos</th>
                <th className="py-2 text-right font-medium">Ativos</th>
                <th className="py-2 text-right font-medium">Ret. esp.</th>
                <th className="py-2 text-right font-medium">Vol.</th>
                <th className="py-2 text-right font-medium">Sharpe</th>
                <th className="py-2 text-right font-medium">Desde então</th>
                <th className="py-2 text-right font-medium">vs IBOV</th>
                <th className="py-2 text-right font-medium">vs CDI</th>
              </tr>
            </thead>
            <tbody>
              {data.map((s) => (
                <SnapshotRow
                  key={s.id}
                  s={s}
                  checked={picked.includes(s.id)}
                  expanded={open === s.id}
                  onCheck={() => toggle(s.id)}
                  onOpen={() => setOpen(open === s.id ? null : s.id)}
                />
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      {picked.length === 2 && <CompareBox a={picked[0]} b={picked[1]} />}
    </div>
  );
}

function Since({ p }: { p: SnapshotPerformance }) {
  if (p.return_pct == null)
    return <span className="text-muted">{p.days_elapsed === 0 ? "hoje" : "—"}</span>;
  return (
    <span className={clsx("tnum font-medium", tone(p.return_pct))}>
      {signed(p.return_pct)}%
      <span className="ml-1 text-[10px] font-normal text-muted">({p.days_elapsed}d)</span>
    </span>
  );
}

function SnapshotRow({
  s,
  checked,
  expanded,
  onCheck,
  onOpen,
}: {
  s: SnapshotSummary;
  checked: boolean;
  expanded: boolean;
  onCheck: () => void;
  onOpen: () => void;
}) {
  const p = s.performance;
  return (
    <>
      <tr className={clsx("border-b border-border-subtle/60", checked && "bg-accent-weak/20")}>
        <td className="py-2">
          <input
            type="checkbox"
            checked={checked}
            onChange={onCheck}
            aria-label={`Comparar registro de ${fmtDate(s.as_of)}`}
          />
        </td>
        <td className="py-2">
          <button onClick={onOpen} className="font-medium text-primary hover:underline">
            {fmtDate(s.as_of)}
          </button>
          <span className="ml-2">
            <Tag tone={s.trigger === "AUTO" ? "neutral" : "info"}>
              {s.trigger === "AUTO" ? "auto" : "manual"}
            </Tag>
          </span>
        </td>
        <td className="py-2 text-secondary">{s.top_holdings.join(", ")}</td>
        <td className="tnum py-2 text-right text-secondary">{s.n_holdings}</td>
        <td className="tnum py-2 text-right">{pct(s.expected_return_pct, 1)}</td>
        <td className="tnum py-2 text-right">{pct(s.expected_volatility_pct, 1)}</td>
        <td className="tnum py-2 text-right font-medium text-primary">
          {fmtNumber(s.expected_sharpe, 2)}
        </td>
        <td className="py-2 text-right">
          <Since p={p} />
        </td>
        <td className={clsx("tnum py-2 text-right", tone(p.excess_vs_ibov_pp))}>
          {signed(p.excess_vs_ibov_pp, 1, " p.p.")}
        </td>
        <td className={clsx("tnum py-2 text-right", tone(p.excess_vs_cdi_pp))}>
          {signed(p.excess_vs_cdi_pp, 1, " p.p.")}
        </td>
      </tr>
      {expanded && (
        <tr className="border-b border-border-subtle/60 bg-surface-2/30">
          <td colSpan={10} className="p-3">
            <SnapshotDetailBox id={s.id} />
          </td>
        </tr>
      )}
    </>
  );
}

function SnapshotDetailBox({ id }: { id: number }) {
  const { data, isLoading, isError } = useSnapshot(id);
  if (isLoading) return <p className="text-[12px] text-muted">carregando…</p>;
  if (isError || !data) return <p className="text-[12px] text-neg">Falha ao carregar o registro.</p>;
  const ret = new Map(data.performance.by_asset.map((a) => [a.ticker, a.return_pct]));
  return (
    <div className="space-y-2">
      <p className="text-[11px] text-muted">
        Registrada com {data.target_count} ativos-alvo, janela de {data.lookback_days} pregões,
        metodologia {data.methodology_version}, CDI {pct(data.portfolio.risk_free_annual_pct)} a.a.
        {data.performance.days_elapsed > 0 && data.performance.coverage_pct < 100 &&
          ` · retorno cobre ${data.performance.coverage_pct}% do peso (ativos sem preço novo ficam de fora)`}
      </p>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[560px] text-[12px]">
          <thead className="text-[10px] uppercase text-muted">
            <tr>
              <th className="py-1 text-left font-medium">Ativo</th>
              <th className="py-1 text-left font-medium">Setor</th>
              <th className="py-1 text-right font-medium">Peso</th>
              <th className="py-1 text-right font-medium">Score</th>
              <th className="py-1 text-right font-medium">Preço no registro</th>
              <th className="py-1 text-right font-medium">Desde então</th>
            </tr>
          </thead>
          <tbody>
            {data.portfolio.holdings.map((h) => {
              const r = ret.get(h.ticker);
              return (
                <tr key={h.ticker} className="border-t border-border-subtle/50">
                  <td className="py-1 font-medium text-primary">{h.ticker}</td>
                  <td className="py-1 text-secondary">{h.sector ?? "—"}</td>
                  <td className="tnum py-1 text-right">{fmtNumber(h.weight_pct, 1)}%</td>
                  <td className="tnum py-1 text-right text-secondary">
                    {h.fundamental_score == null ? "—" : Math.round(h.fundamental_score)}
                  </td>
                  <td className="tnum py-1 text-right text-secondary">
                    {h.price == null ? "—" : `R$ ${fmtNumber(h.price, 2)}`}
                  </td>
                  <td className={clsx("tnum py-1 text-right", tone(r))}>
                    {r == null ? "—" : `${signed(r)}%`}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function CompareBox({ a, b }: { a: number; b: number }) {
  const { data, isLoading, isError } = useSnapshotCompare(a, b);
  if (isLoading) return <LoadingCard rows={3} />;
  if (isError || !data)
    return (
      <Card className="p-4 text-[13px] text-neg">Não foi possível comparar os registros.</Card>
    );
  const d = data.delta;
  return (
    <Card className="space-y-4 p-4">
      <div>
        <p className="text-[10px] font-semibold uppercase tracking-wider text-muted">
          Comparação: {fmtDate(data.a.as_of)} → {fmtDate(data.b.as_of)}
        </p>
        <p className="mt-1 text-[12px] text-secondary">
          Giro (turnover) de <strong className="text-primary">{fmtNumber(data.turnover_pct, 1)}%</strong>{" "}
          da carteira: é quanto teria de ser negociado para sair de uma composição à outra.
          {!data.same_methodology && (
            <span className="ml-1 text-warn">
              Atenção: as duas foram calculadas com versões diferentes da metodologia.
            </span>
          )}
        </p>
      </div>

      <div className="grid gap-3 sm:grid-cols-4">
        <Delta label="Retorno esperado" v={d.expected_return_pct} unit=" p.p." />
        <Delta label="Volatilidade" v={d.expected_volatility_pct} unit=" p.p." invert />
        <Delta label="Sharpe" v={d.expected_sharpe} />
        <Delta label="Nº de ativos" v={d.n_holdings} digits={0} />
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <div>
          <p className="mb-1 text-[11px] font-semibold text-pos">Entraram ({data.entered.length})</p>
          {data.entered.length === 0 ? (
            <p className="text-[12px] text-muted">nenhum</p>
          ) : (
            data.entered.map((x) => (
              <p key={x.ticker} className="flex justify-between text-[12px]">
                <span className="font-medium text-primary">{x.ticker}</span>
                <span className="tnum text-secondary">{fmtNumber(x.weight_pct, 1)}%</span>
              </p>
            ))
          )}
        </div>
        <div>
          <p className="mb-1 text-[11px] font-semibold text-neg">Saíram ({data.exited.length})</p>
          {data.exited.length === 0 ? (
            <p className="text-[12px] text-muted">nenhum</p>
          ) : (
            data.exited.map((x) => (
              <p key={x.ticker} className="flex justify-between text-[12px]">
                <span className="font-medium text-primary">{x.ticker}</span>
                <span className="tnum text-secondary">{fmtNumber(x.weight_pct, 1)}%</span>
              </p>
            ))
          )}
        </div>
        <div>
          <p className="mb-1 text-[11px] font-semibold text-secondary">
            Mudaram de peso ({data.changed.length})
          </p>
          {data.changed.map((x) => (
            <p key={x.ticker} className="flex justify-between gap-2 text-[12px]">
              <span className="font-medium text-primary">{x.ticker}</span>
              <span className="tnum text-secondary">
                {fmtNumber(x.from_pct, 1)}% → {fmtNumber(x.to_pct, 1)}%{" "}
                <span className={tone(x.delta_pp)}>({signed(x.delta_pp, 1)})</span>
              </span>
            </p>
          ))}
        </div>
      </div>
    </Card>
  );
}

function Delta({
  label,
  v,
  unit = "",
  digits = 2,
  invert = false,
}: {
  label: string;
  v: number | null;
  unit?: string;
  digits?: number;
  invert?: boolean; // volatilidade: subir é "pior"
}) {
  const t = v == null || v === 0 ? "text-secondary" : (v > 0) !== invert ? "text-pos" : "text-neg";
  return (
    <div className="rounded-md bg-surface-2/40 p-2.5">
      <p className="text-[10px] uppercase tracking-wider text-muted">{label}</p>
      <p className={clsx("tnum mt-0.5 text-[15px] font-semibold", t)}>{signed(v, digits, unit)}</p>
    </div>
  );
}
