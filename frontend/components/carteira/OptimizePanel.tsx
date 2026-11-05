"use client";

import { useState } from "react";

import { clsx } from "clsx";

import { useApplyPortfolioOptimize, usePortfolioOptimizePreview } from "@/lib/hooks";
import { fmtNumber, fmtPrice } from "@/lib/format";
import { Card } from "@/components/ui/primitives";

/** Botão + painel que recalcula os pesos de uma carteira existente para maximizar o
 * Índice de Sharpe esperado (mesmos ativos, mesmo capital — só redistribui entre
 * eles). Abre uma pré-visualização antes de aplicar, no mesmo padrão da SelectionBar. */
export function OptimizePanel({ portfolioId }: { portfolioId: number }) {
  const [open, setOpen] = useState(false);
  const preview = usePortfolioOptimizePreview(portfolioId, open);
  const apply = useApplyPortfolioOptimize(portfolioId);

  if (!open) {
    return (
      <button
        onClick={() => setOpen(true)}
        className="text-[12px] text-accent hover:underline"
      >
        otimizar pesos (máx. Sharpe)
      </button>
    );
  }

  const data = preview.data;

  function close() {
    setOpen(false);
    apply.reset();
  }

  return (
    <Card className="space-y-3 p-4">
      <div className="flex items-center justify-between">
        <p className="text-[12px] font-semibold uppercase tracking-wide text-muted">
          Otimização de pesos — máxima Sharpe
        </p>
        <button onClick={close} className="text-[12px] text-muted hover:text-primary">
          fechar
        </button>
      </div>

      {preview.isLoading ? (
        <p className="text-[13px] text-muted">Calculando pesos ótimos…</p>
      ) : preview.isError || !data ? (
        <p className="text-[13px] text-neg">Falha ao calcular a otimização.</p>
      ) : !data.data_ok ? (
        <p className="text-[13px] text-muted">{data.note}</p>
      ) : (
        <>
          <p className="text-[12px] leading-relaxed text-muted">{data.methodology}</p>
          {data.note && <p className="text-[12px] text-warn">{data.note}</p>}

          <div className="grid grid-cols-3 gap-3 sm:w-fit">
            <Stat
              label="Retorno esp. a.a."
              current={`${fmtNumber(data.current_return_pct)}%`}
              target={`${fmtNumber(data.optimized_return_pct)}%`}
            />
            <Stat
              label="Volatilidade a.a."
              current={`${fmtNumber(data.current_volatility_pct)}%`}
              target={`${fmtNumber(data.optimized_volatility_pct)}%`}
            />
            <Stat
              label="Sharpe esperado"
              current={fmtNumber(data.current_sharpe)}
              target={fmtNumber(data.optimized_sharpe)}
              highlight
            />
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-[12px]">
              <thead className="text-[10px] uppercase text-muted">
                <tr className="border-b border-border-subtle">
                  <th className="px-2 py-1.5 text-left font-medium">Ativo</th>
                  <th className="px-2 py-1.5 text-right font-medium">Peso atual</th>
                  <th className="px-2 py-1.5 text-right font-medium">Peso ótimo</th>
                  <th className="px-2 py-1.5 text-right font-medium">Qtd. atual</th>
                  <th className="px-2 py-1.5 text-right font-medium">Qtd. ótima</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border-subtle">
                {data.holdings.map((h) => (
                  <tr key={h.ticker} className={clsx(!h.included && "opacity-50")}>
                    <td className="px-2 py-1.5 font-medium text-primary">{h.ticker}</td>
                    <td className="tnum px-2 py-1.5 text-right text-secondary">
                      {h.current_weight_pct != null ? `${fmtNumber(h.current_weight_pct, 1)}%` : "—"}
                    </td>
                    <td className="tnum px-2 py-1.5 text-right font-medium text-primary">
                      {h.target_weight_pct != null ? `${fmtNumber(h.target_weight_pct, 1)}%` : "—"}
                    </td>
                    <td className="tnum px-2 py-1.5 text-right text-secondary">
                      {fmtNumber(h.current_quantity, 2)}
                    </td>
                    <td className="tnum px-2 py-1.5 text-right font-medium text-primary">
                      {h.target_quantity != null ? fmtNumber(h.target_quantity, 2) : h.included ? "sai" : "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <p className="text-[11px] text-muted">
            Capital redistribuído: {fmtPrice(data.capital_considered)} · peso máx. por ativo:{" "}
            {fmtNumber(data.weight_cap_pct, 0)}% · ao aplicar, o preço médio dos ativos reajustados
            passa a ser o preço atual.
          </p>

          <div className="flex items-center gap-3">
            <button
              onClick={() => apply.mutate(undefined, { onSuccess: close })}
              disabled={apply.isPending}
              className="rounded-md bg-accent px-3 py-1.5 text-[13px] font-medium text-white disabled:opacity-60"
            >
              {apply.isPending ? "Aplicando…" : "Aplicar pesos ótimos"}
            </button>
            <button onClick={close} className="text-[12px] text-muted hover:text-primary">
              Cancelar
            </button>
            {apply.isError && (
              <span className="text-[11px] text-neg">
                Falha ao aplicar: {(apply.error as Error)?.message ?? "erro desconhecido"}
              </span>
            )}
          </div>
        </>
      )}
    </Card>
  );
}

function Stat({
  label,
  current,
  target,
  highlight,
}: {
  label: string;
  current: string;
  target: string;
  highlight?: boolean;
}) {
  return (
    <div>
      <p className="text-[10px] uppercase tracking-wide text-muted">{label}</p>
      <p className="tnum text-[13px] text-muted">{current}</p>
      <p className={clsx("tnum text-[14px] font-semibold", highlight ? "text-accent" : "text-primary")}>
        → {target}
      </p>
    </div>
  );
}
