"use client";

import Link from "next/link";
import { useState } from "react";

import { clsx } from "clsx";

import { usePortfolio, usePositionMutation } from "@/lib/hooks";
import { fmtCompact, fmtPrice } from "@/lib/format";
import type { Position } from "@/lib/types";
import { Card, Delta } from "@/components/ui/primitives";
import { ErrorState, LoadingCard } from "@/components/ui/states";
import { CompositionCharts } from "./CompositionCharts";
import { OptimizePanel } from "./OptimizePanel";
import { PerformanceChart } from "./PerformanceChart";
import { PositionForm } from "./PositionForm";

function Kpi({ label, value, sub }: { label: string; value: React.ReactNode; sub?: React.ReactNode }) {
  return (
    <Card className="p-3">
      <p className="text-[11px] uppercase tracking-wide text-muted">{label}</p>
      <p className="tnum text-lg font-semibold text-primary">{value}</p>
      {sub && <p className="tnum text-[12px]">{sub}</p>}
    </Card>
  );
}

export function PortfolioDashboard({ portfolioId }: { portfolioId: number }) {
  const { data, isLoading, isError, error, refetch } = usePortfolio(portfolioId);
  const { remove } = usePositionMutation(portfolioId);
  const [form, setForm] = useState<"new" | Position | null>(null);

  if (isLoading) return <LoadingCard rows={8} />;
  if (isError || !data)
    return (
      <Card>
        <ErrorState error={error} onRetry={() => refetch()} />
      </Card>
    );

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <Link href="/carteira" className="text-[12px] text-muted hover:text-secondary">
          ← Carteiras
        </Link>
        {data.as_of && <span className="text-[11px] text-muted">preços de {data.as_of}</span>}
      </div>

      <h1 className="text-xl font-semibold tracking-tight">{data.name}</h1>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <Kpi label="Patrimônio" value={fmtPrice(data.total_value)} />
        <Kpi
          label="Resultado"
          value={data.result_abs != null ? fmtPrice(data.result_abs) : "—"}
          sub={<Delta value={data.result_pct} />}
        />
        <Kpi label="Custo total" value={data.total_cost != null ? fmtPrice(data.total_cost) : "—"} />
        <Kpi
          label="Ativos"
          value={data.n_assets}
          sub={
            data.n_priced < data.n_assets ? (
              <span className="text-warn">{data.n_assets - data.n_priced} sem preço</span>
            ) : null
          }
        />
      </div>

      {data.n_assets > 0 && <PerformanceChart portfolioId={portfolioId} />}
      {data.n_assets > 0 && <CompositionCharts portfolioId={portfolioId} />}
      {data.n_assets >= 2 && <OptimizePanel portfolioId={portfolioId} />}

      <Card className="overflow-hidden">
        <div className="flex items-center justify-between border-b border-border-subtle px-4 py-2">
          <p className="text-[10px] font-semibold uppercase tracking-wider text-muted">Posições</p>
          {form === null && (
            <button
              onClick={() => setForm("new")}
              className="text-[12px] text-accent hover:underline"
            >
              + adicionar ativo
            </button>
          )}
        </div>

        {form !== null && (
          <div className="p-3">
            <PositionForm
              portfolioId={portfolioId}
              editing={form === "new" ? null : form}
              onDone={() => setForm(null)}
            />
          </div>
        )}

        {data.positions.length === 0 ? (
          <p className="p-6 text-center text-[13px] text-muted">
            Nenhuma posição ainda. Adicione ativos para acompanhar a carteira.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[760px] text-[13px]">
              <thead>
                <tr className="border-b border-border-subtle text-[11px] uppercase text-muted">
                  <th className="px-4 py-2 text-left font-medium">Ativo</th>
                  <th className="px-4 py-2 text-right font-medium">Qtd</th>
                  <th className="px-4 py-2 text-right font-medium">Preço médio</th>
                  <th className="px-4 py-2 text-right font-medium">Preço atual</th>
                  <th className="px-4 py-2 text-right font-medium">Valor</th>
                  <th className="px-4 py-2 text-right font-medium">Resultado</th>
                  <th className="px-4 py-2 text-right font-medium">Peso</th>
                  <th className="px-4 py-2" />
                </tr>
              </thead>
              <tbody className="divide-y divide-border-subtle">
                {data.positions.map((p) => (
                  <tr key={p.ticker} className="hover:bg-surface-2/40">
                    <td className="px-4 py-2">
                      <Link href={`/empresas/${p.ticker}`} className="font-medium text-primary hover:underline">
                        {p.ticker}
                      </Link>
                      <span className="block text-[10px] text-muted">{p.sector ?? ""}</span>
                    </td>
                    <td className="tnum px-4 py-2 text-right">{p.quantity.toLocaleString("pt-BR")}</td>
                    <td className="tnum px-4 py-2 text-right">{fmtPrice(p.avg_price)}</td>
                    <td className="tnum px-4 py-2 text-right">{fmtPrice(p.price)}</td>
                    <td className="tnum px-4 py-2 text-right">
                      {p.value != null ? `R$ ${fmtCompact(p.value)}` : "—"}
                    </td>
                    <td className="tnum px-4 py-2 text-right">
                      <Delta value={p.result_pct} className="text-[12px]" />
                    </td>
                    <td className="tnum px-4 py-2 text-right">
                      {p.weight != null ? `${p.weight.toFixed(1)}%` : "—"}
                    </td>
                    <td className="px-3 py-2 text-right">
                      <button
                        onClick={() => setForm(p)}
                        className="text-[11px] text-muted hover:text-secondary"
                      >
                        editar
                      </button>
                      <button
                        onClick={() => remove.mutate(p.ticker)}
                        className={clsx("ml-2 text-[11px] text-muted hover:text-neg", remove.isPending && "opacity-50")}
                      >
                        remover
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <p className="border-t border-border-subtle pt-4 text-[11px] leading-relaxed text-muted">
        Conteúdo informacional. A evolução da carteira é hipotética (mantém as posições atuais no
        período, ignora aportes e retiradas). Não é recomendação de investimento.
      </p>
    </div>
  );
}
