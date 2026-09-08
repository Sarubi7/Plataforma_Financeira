"use client";

import { useMarketMap } from "@/lib/hooks";
import { fmtDate } from "@/lib/format";
import { Card, SectionHeader } from "@/components/ui/primitives";
import { Heatmap } from "@/components/ui/Heatmap";
import { ErrorState, LoadingCard } from "@/components/ui/states";

export function MarketMap() {
  const { data, isLoading, isError, error, refetch } = useMarketMap();

  return (
    <section>
      <SectionHeader
        title="Mapa do mercado"
        hint="Tamanho = valor de mercado · cor = variação no dia"
        action={
          data?.as_of ? (
            <span className="text-[11px] text-muted">ref. {fmtDate(data.as_of)}</span>
          ) : null
        }
      />
      <Card className="overflow-hidden">
        {isError ? (
          <ErrorState error={error} onRetry={() => refetch()} />
        ) : isLoading ? (
          <LoadingCard rows={4} />
        ) : (
          <>
            <Heatmap nodes={data!.nodes} />
            {!data!.has_market_cap && (
              <p className="border-t border-border-subtle px-3 py-2 text-[10px] text-muted">
                Valor de mercado ainda não coletado para todos os ativos — tiles dimensionados de
                forma aproximada.
              </p>
            )}
          </>
        )}
      </Card>
    </section>
  );
}
