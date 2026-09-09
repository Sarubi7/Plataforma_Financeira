"use client";

import Link from "next/link";

import { useWatchlistMovements, useWhatChanged } from "@/lib/hooks";
import { fmtByUnit, fmtChangePct, fmtDate } from "@/lib/format";
import { Card, Delta, SectionHeader } from "@/components/ui/primitives";
import { ErrorState, LoadingCard } from "@/components/ui/states";

export function WhatChanged() {
  const { data, isLoading, isError, error, refetch } = useWhatChanged();
  const { data: moves } = useWatchlistMovements();

  const nothing =
    (!data || data.length === 0) && (!moves || moves.movements.length === 0);

  return (
    <section>
      <SectionHeader title="O que mudou" hint="Mercado vs. pregão anterior e watchlist na semana" />
      <Card>
        {isError ? (
          <ErrorState error={error} onRetry={() => refetch()} />
        ) : isLoading ? (
          <LoadingCard rows={3} />
        ) : nothing ? (
          <p className="p-6 text-center text-[13px] text-muted">
            Nada relevante mudou, ou ainda não há histórico suficiente.
          </p>
        ) : (
          <div className="divide-y divide-border-subtle">
            {data && data.length > 0 && (
              <div>
                <p className="px-4 pt-3 text-[10px] font-semibold uppercase tracking-wider text-muted">
                  Mercado
                </p>
                <ul>
                  {data.map((c) => (
                    <li key={c.code} className="flex items-center justify-between gap-3 px-4 py-2">
                      <div className="min-w-0">
                        <p className="text-[13px] text-primary">{c.name}</p>
                        <p className="tnum text-[11px] text-muted">
                          {fmtByUnit(c.previous_value, c.unit)} ({fmtDate(c.previous_date)}) →{" "}
                          {fmtByUnit(c.latest_value, c.unit)} ({fmtDate(c.latest_date)})
                        </p>
                      </div>
                      <Delta value={c.change_pct} className="text-[13px]" />
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {moves && moves.movements.length > 0 && (
              <div>
                <p className="px-4 pt-3 text-[10px] font-semibold uppercase tracking-wider text-muted">
                  Watchlist · variação na semana ≥ {moves.threshold_pct}%
                </p>
                <ul>
                  {moves.movements.map((m) => (
                    <li key={m.ticker} className="flex items-center justify-between gap-3 px-4 py-2">
                      <div className="min-w-0">
                        <Link
                          href={`/empresas/${m.ticker}`}
                          className="text-[13px] font-medium text-primary hover:underline"
                        >
                          {m.ticker}
                        </Link>
                        <p className="text-[11px] text-muted">
                          {m.name} · lista {m.watchlist}
                        </p>
                      </div>
                      <span
                        className={`tnum text-[13px] font-medium ${
                          m.change_week_pct >= 0 ? "text-pos" : "text-neg"
                        }`}
                      >
                        {fmtChangePct(m.change_week_pct)}
                      </span>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}
      </Card>
    </section>
  );
}
