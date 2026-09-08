"use client";

import { useMovers } from "@/lib/hooks";
import { fmtCompact, fmtDate } from "@/lib/format";
import type { Mover } from "@/lib/types";
import { Card, Delta, SectionHeader } from "@/components/ui/primitives";
import { ErrorState, LoadingCard } from "@/components/ui/states";

function MoverList({ title, items, metric }: { title: string; items: Mover[]; metric: "change" | "volume" }) {
  return (
    <Card className="p-4">
      <p className="mb-2 text-[10px] font-semibold uppercase tracking-wider text-muted">{title}</p>
      <ul className="space-y-1.5">
        {items.length === 0 && <li className="text-[12px] text-muted">—</li>}
        {items.map((m) => (
          <li key={m.ticker} className="flex items-center justify-between gap-2 text-[13px]">
            <span className="tnum font-medium text-primary">{m.ticker}</span>
            <span className="flex-1 truncate text-[11px] text-muted">{m.sector ?? ""}</span>
            {metric === "change" ? (
              <Delta value={m.change_pct} className="text-[12px]" />
            ) : (
              <span className="tnum text-[12px] text-secondary">{fmtCompact(m.volume)}</span>
            )}
          </li>
        ))}
      </ul>
    </Card>
  );
}

export function TopMovers() {
  const { data, isLoading, isError, error, refetch } = useMovers(6);

  return (
    <section>
      <SectionHeader title="Principais movimentos" hint="No pregão mais recente disponível" />
      {isError ? (
        <Card>
          <ErrorState error={error} onRetry={() => refetch()} />
        </Card>
      ) : isLoading ? (
        <div className="grid gap-3 md:grid-cols-3">
          {[0, 1, 2].map((i) => (
            <LoadingCard key={i} />
          ))}
        </div>
      ) : (
        <div className="grid gap-3 md:grid-cols-3">
          <MoverList title="Maiores altas" items={data!.gainers} metric="change" />
          <MoverList title="Maiores quedas" items={data!.losers} metric="change" />
          <MoverList title="Maior volume" items={data!.most_active} metric="volume" />
        </div>
      )}
      <p className="mt-2 text-[10px] text-muted">
        {data?.as_of && `Preços de ${fmtDate(data.as_of)}. `}Fonte: Yahoo Finance.
      </p>
    </section>
  );
}
