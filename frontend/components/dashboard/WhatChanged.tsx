"use client";

import { useWhatChanged } from "@/lib/hooks";
import { fmtByUnit, fmtDate } from "@/lib/format";
import { Card, Delta, SectionHeader } from "@/components/ui/primitives";
import { EmptyState, ErrorState, LoadingCard } from "@/components/ui/states";

export function WhatChanged() {
  const { data, isLoading, isError, error, refetch } = useWhatChanged();

  return (
    <section>
      <SectionHeader title="O que mudou" hint="Comparado ao pregão anterior — apenas dados históricos" />
      <Card>
        {isError ? (
          <ErrorState error={error} onRetry={() => refetch()} />
        ) : isLoading ? (
          <LoadingCard rows={3} />
        ) : !data || data.length === 0 ? (
          <EmptyState message="Nada relevante mudou, ou ainda não há histórico de dois pregões." />
        ) : (
          <ul className="divide-y divide-border-subtle">
            {data.map((c) => (
              <li key={c.code} className="flex items-center justify-between gap-3 px-4 py-2.5">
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
        )}
      </Card>
    </section>
  );
}
