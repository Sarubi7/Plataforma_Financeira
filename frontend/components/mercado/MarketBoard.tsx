"use client";

import { useState } from "react";

import { clsx } from "clsx";

import { useBoard } from "@/lib/hooks";
import { fmtByUnit } from "@/lib/format";
import type { IndicatorOut } from "@/lib/types";
import { Card, Delta } from "@/components/ui/primitives";
import { DataStatusBadge } from "@/components/ui/DataStatusBadge";
import { ErrorState, LoadingCard } from "@/components/ui/states";
import { IndicatorHistoryChart } from "./IndicatorHistoryChart";

function IndicatorRow({
  ind,
  selected,
  onSelect,
}: {
  ind: IndicatorOut;
  selected: boolean;
  onSelect: () => void;
}) {
  const unavailable = ind.data.value == null;
  return (
    <button
      onClick={onSelect}
      disabled={unavailable}
      className={clsx(
        "flex w-full items-center gap-3 px-4 py-2.5 text-left",
        selected ? "bg-surface-2" : "hover:bg-surface-2/60",
        unavailable && "cursor-default opacity-60",
      )}
    >
      <div className="min-w-0 flex-1">
        <p className="text-[13px] text-primary">{ind.name}</p>
        <DataStatusBadge
          source={ind.data.source}
          asOf={ind.data.as_of}
          fetchedAt={ind.data.fetched_at}
          confidence={ind.data.confidence}
          stale={ind.data.stale}
        />
      </div>
      <span className="tnum text-[14px] font-medium text-primary">
        {unavailable ? "—" : fmtByUnit(ind.data.value, ind.unit)}
      </span>
      <span className="w-16 text-right">
        {!unavailable && <Delta value={ind.change_pct} className="text-[12px]" />}
      </span>
    </button>
  );
}

function Group({
  title,
  items,
  selected,
  onSelect,
}: {
  title: string;
  items: IndicatorOut[];
  selected: string | null;
  onSelect: (i: IndicatorOut) => void;
}) {
  return (
    <Card>
      <p className="border-b border-border-subtle px-4 py-2 text-[10px] font-semibold uppercase tracking-wider text-muted">
        {title}
      </p>
      <div className="divide-y divide-border-subtle">
        {items.map((ind) => (
          <IndicatorRow
            key={ind.code}
            ind={ind}
            selected={selected === ind.code}
            onSelect={() => onSelect(ind)}
          />
        ))}
      </div>
    </Card>
  );
}

export function MarketBoard() {
  const { data, isLoading, isError, error, refetch } = useBoard();
  const [sel, setSel] = useState<IndicatorOut | null>(null);

  if (isError)
    return (
      <Card>
        <ErrorState error={error} onRetry={() => refetch()} />
      </Card>
    );
  if (isLoading)
    return (
      <div className="grid gap-3 lg:grid-cols-3">
        {[0, 1, 2].map((i) => (
          <LoadingCard key={i} />
        ))}
      </div>
    );

  const selected = sel ?? data!.brasil.find((i) => i.data.value != null) ?? null;

  return (
    <div className="space-y-6">
      {selected && (
        <Card className="p-4">
          <IndicatorHistoryChart code={selected.code} name={selected.name} />
        </Card>
      )}
      <div className="grid gap-3 lg:grid-cols-3">
        <Group title="Brasil" items={data!.brasil} selected={selected?.code ?? null} onSelect={setSel} />
        <Group
          title="Internacional"
          items={data!.internacional}
          selected={selected?.code ?? null}
          onSelect={setSel}
        />
        <Group
          title="Commodities"
          items={data!.commodities}
          selected={selected?.code ?? null}
          onSelect={setSel}
        />
      </div>
      <p className="text-[10px] text-muted">
        Índices internacionais e commodities vêm do Yahoo Finance (best-effort) e podem ficar sem
        atualização sem aviso. Selic, CDI, câmbio PTAX e IPCA vêm de fontes oficiais (BACEN, IBGE).
      </p>
    </div>
  );
}
