"use client";

import { useMemo, useState } from "react";

import { clsx } from "clsx";

import { useCompanyConsensus, useConsensusRanking } from "@/lib/hooks";
import { fmtNumber } from "@/lib/format";
import { Card } from "@/components/ui/primitives";
import { LoadingCard } from "@/components/ui/states";
import {
  ConsensusDistributionCard,
  ConsensusFootnotes,
  ConsensusScenarioCard,
  ConsensusSummaryCards,
} from "@/components/empresas/ConsensusPanel";
import { AnalystRangeChart } from "./AnalystRangeChart";
import { RecommendationTrendChart } from "./RecommendationTrendChart";

const pct = (v: number | null | undefined, d = 1) => (v == null ? "—" : `${fmtNumber(v, d)}%`);

export function ConsensusAnalysisView() {
  const [ticker, setTicker] = useState("");

  const covered = useConsensusRanking({ limit: 200, sort: "discount_vs_median_pct", order: "desc" });

  const tickersAz = useMemo(
    () => [...(covered.data?.items ?? [])].sort((a, b) => a.ticker.localeCompare(b.ticker)),
    [covered.data],
  );
  const top10 = useMemo(() => (covered.data?.items ?? []).slice(0, 10), [covered.data]);

  const effectiveTicker = ticker || tickersAz[0]?.ticker || "";
  const detail = useCompanyConsensus(effectiveTicker, !!effectiveTicker);

  return (
    <div className="space-y-4">
      <Card className="flex flex-wrap items-end gap-3 p-4">
        <label className="flex flex-col gap-1">
          <span className="text-[10px] uppercase text-muted">Ativo</span>
          <select
            value={effectiveTicker}
            onChange={(e) => setTicker(e.target.value)}
            disabled={covered.isLoading || tickersAz.length === 0}
            className="w-64 rounded-md border border-border-subtle bg-inset px-3 py-1.5 text-[13px]"
          >
            {tickersAz.map((i) => (
              <option key={i.ticker} value={i.ticker}>
                {i.ticker} — {i.name}
              </option>
            ))}
          </select>
        </label>
        <span className="pb-1.5 text-[12px] text-muted">
          {covered.isLoading
            ? "carregando…"
            : `${tickersAz.length} ativos com cobertura de analistas (Yahoo Finance)`}
        </span>
      </Card>

      <Card className="space-y-3 p-4">
        <p className="text-[10px] font-semibold uppercase tracking-wider text-muted">
          Distribuição de preços-alvo dos analistas vs. preço atual
        </p>
        {!effectiveTicker || detail.isLoading ? (
          <LoadingCard rows={2} />
        ) : detail.isError || !detail.data ? (
          <p className="py-6 text-center text-[13px] text-muted">
            Sem cobertura de analistas para {effectiveTicker}.
          </p>
        ) : (
          <AnalystRangeChart
            low={detail.data.target_low}
            high={detail.data.target_high}
            mean={detail.data.target_mean}
            median={detail.data.target_median}
            price={detail.data.price}
          />
        )}
      </Card>

      {!effectiveTicker || detail.isLoading ? (
        <Card className="p-4">
          <LoadingCard rows={4} />
        </Card>
      ) : detail.isError || !detail.data ? (
        <Card className="p-4 text-center text-[13px] text-muted">
          Sem cobertura de analistas para {effectiveTicker}.
        </Card>
      ) : (
        <>
          <ConsensusSummaryCards data={detail.data} />
          <ConsensusScenarioCard data={detail.data} />

          <Card className="space-y-3 p-4">
            <p className="text-[10px] font-semibold uppercase tracking-wider text-muted">
              Recomendações dos analistas ao longo do tempo
            </p>
            <RecommendationTrendChart trend={detail.data.trend} asOf={detail.data.as_of} />
          </Card>

          <ConsensusDistributionCard data={detail.data} />
          <ConsensusFootnotes data={detail.data} />
        </>
      )}

      <Card className="p-4">
        <p className="mb-3 text-[10px] font-semibold uppercase tracking-wider text-muted">
          Top 10 mais descontadas (vs. alvo mediano)
        </p>
        {covered.isLoading ? (
          <LoadingCard rows={4} />
        ) : top10.length === 0 ? (
          <p className="text-[13px] text-muted">Nenhum ativo com cobertura de analistas.</p>
        ) : (
          <div className="space-y-1.5">
            {top10.map((i) => (
              <button
                key={i.ticker}
                onClick={() => setTicker(i.ticker)}
                className={clsx(
                  "flex w-full items-center gap-3 rounded-md px-2 py-1.5 text-left text-[13px] transition-colors hover:bg-surface-2/50",
                  effectiveTicker === i.ticker && "bg-surface-2/70",
                )}
              >
                <span className="w-16 shrink-0 font-medium text-primary">{i.ticker}</span>
                <span className="h-2 flex-1 overflow-hidden rounded bg-surface-2">
                  <span
                    className="block h-full rounded bg-[var(--pos)]"
                    style={{
                      width: `${Math.min(100, Math.max(2, i.discount_vs_median_pct ?? 0))}%`,
                    }}
                  />
                </span>
                <span className="tnum w-14 shrink-0 text-right text-pos">
                  {pct(i.discount_vs_median_pct)}
                </span>
              </button>
            ))}
          </div>
        )}
        <p className="mt-3 text-[10px] text-muted">
          Clique num ativo para ver sua distribuição de alvos no gráfico acima.
        </p>
      </Card>
    </div>
  );
}
