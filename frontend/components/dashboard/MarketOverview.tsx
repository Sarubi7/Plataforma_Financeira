"use client";

import { useOverview } from "@/lib/hooks";
import { fmtByUnit } from "@/lib/format";
import type { OverviewCard } from "@/lib/types";
import { Card, Delta, SectionHeader } from "@/components/ui/primitives";
import { DataStatusBadge } from "@/components/ui/DataStatusBadge";
import { Sparkline } from "@/components/ui/Sparkline";
import { ErrorState, Skeleton } from "@/components/ui/states";

function OverviewTile({ card }: { card: OverviewCard }) {
  const { data } = card;
  const unavailable = data.value == null;
  return (
    <Card className="flex flex-col gap-2 p-4">
      <div className="flex items-baseline justify-between">
        <span className="text-[12px] font-medium text-secondary">{card.name}</span>
        {!unavailable && <Delta value={card.change_pct} className="text-[13px]" />}
      </div>

      {unavailable ? (
        <div className="py-1.5 text-[13px] text-muted">dado não disponível</div>
      ) : (
        <div className="flex items-end justify-between gap-2">
          <span className="tnum text-2xl font-semibold tracking-tight text-primary">
            {fmtByUnit(data.value, card.unit)}
          </span>
          <Sparkline data={card.spark} />
        </div>
      )}

      <DataStatusBadge
        source={data.source}
        asOf={data.as_of}
        fetchedAt={data.fetched_at}
        confidence={data.confidence}
        stale={data.stale}
      />
    </Card>
  );
}

export function MarketOverview() {
  const { data, isLoading, isError, error, refetch } = useOverview();

  return (
    <section>
      <SectionHeader title="Panorama do mercado" hint="Índices e macro — dado mais recente disponível" />
      {isError ? (
        <Card>
          <ErrorState error={error} onRetry={() => refetch()} />
        </Card>
      ) : isLoading ? (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5">
          {Array.from({ length: 5 }).map((_, i) => (
            <Skeleton key={i} className="h-[116px]" />
          ))}
        </div>
      ) : (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5">
          {data!.map((c) => (
            <OverviewTile key={c.code} card={c} />
          ))}
        </div>
      )}
    </section>
  );
}
