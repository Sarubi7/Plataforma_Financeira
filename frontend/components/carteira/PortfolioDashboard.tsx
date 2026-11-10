"use client";

import Link from "next/link";
import { useState } from "react";

import { clsx } from "clsx";

import { useBulkUpdatePositions, usePortfolio, usePositionMutation } from "@/lib/hooks";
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
  const bulkUpdate = useBulkUpdatePositions(portfolioId);
  const [form, setForm] = useState<"new" | Position | null>(null);
  const [bulkEditing, setBulkEditing] = useState(false);
  const [draft, setDraft] = useState<Record<string, string>>({});
  const [bulkMsg, setBulkMsg] = useState<string | null>(null);

  if (isLoading) return <LoadingCard rows={8} />;
  if (isError || !data)
    return (
      <Card>
        <ErrorState error={error} onRetry={() => refetch()} />
      </Card>
    );

  function startBulkEdit() {
    setDraft(
      Object.fromEntries(
        (data!.positions ?? []).map((p) => [p.ticker, p.avg_price != null ? String(p.avg_price) : ""]),
      ),
    );
    setBulkMsg(null);
    setBulkEditing(true);
  }

  function cancelBulkEdit() {
    setBulkEditing(false);
    setDraft({});
    setBulkMsg(null);
  }

  async function saveBulkEdit() {
    const items = Object.entries(draft)
      .map(([ticker, raw]) => ({ ticker, avg_price: raw.trim() ? Number(raw.replace(",", ".")) : undefined }))
      .filter((it) => it.avg_price !== undefined && !Number.isNaN(it.avg_price) && it.avg_price! > 0) as {
      ticker: string;
      avg_price: number;
    }[];
    if (items.length === 0) {
      setBulkMsg("Preencha ao menos um preço médio.");
      return;
    }
    try {
      const result = await bulkUpdate.mutateAsync(items);
      setBulkMsg(
        `${result.updated} posiç${result.updated === 1 ? "ão atualizada" : "ões atualizadas"}` +
          (result.not_found.length ? ` · não encontrados: ${result.not_found.join(", ")}` : ""),
      );
      setBulkEditing(false);
      setDraft({});
    } catch {
      setBulkMsg("Falha ao salvar. Tente novamente.");
    }
  }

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
          <div className="flex items-center gap-3">
            {bulkEditing ? (
              <>
                <button
                  onClick={saveBulkEdit}
                  disabled={bulkUpdate.isPending}
                  className="rounded-md bg-accent px-2.5 py-1 text-[12px] font-medium text-white disabled:opacity-60"
                >
                  {bulkUpdate.isPending ? "Salvando…" : "Salvar preços"}
                </button>
                <button onClick={cancelBulkEdit} className="text-[12px] text-muted hover:text-primary">
                  cancelar
                </button>
              </>
            ) : (
              form === null && (
                <>
                  {data.positions.length > 0 && (
                    <button
                      onClick={startBulkEdit}
                      className="text-[12px] text-accent hover:underline"
                    >
                      preencher preços médios
                    </button>
                  )}
                  <button
                    onClick={() => setForm("new")}
                    className="text-[12px] text-accent hover:underline"
                  >
                    + adicionar ativo
                  </button>
                </>
              )
            )}
          </div>
        </div>

        {bulkMsg && (
          <p className="border-b border-border-subtle px-4 py-2 text-[12px] text-secondary">{bulkMsg}</p>
        )}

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
                    <td className="tnum px-4 py-2 text-right">
                      {bulkEditing ? (
                        <input
                          value={draft[p.ticker] ?? ""}
                          onChange={(e) => setDraft((d) => ({ ...d, [p.ticker]: e.target.value }))}
                          placeholder="0,00"
                          inputMode="decimal"
                          className="tnum w-24 rounded border border-border-subtle bg-inset px-1.5 py-1 text-right text-[13px]"
                        />
                      ) : (
                        fmtPrice(p.avg_price)
                      )}
                    </td>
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
                      {!bulkEditing && (
                        <>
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
                        </>
                      )}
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
