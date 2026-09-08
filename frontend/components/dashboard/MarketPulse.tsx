"use client";

import { usePulse } from "@/lib/hooks";
import { fmtDate } from "@/lib/format";
import { Card, SectionHeader } from "@/components/ui/primitives";
import { EmptyState, ErrorState, LoadingCard } from "@/components/ui/states";

export function MarketPulse() {
  const { data, isLoading, isError, error, refetch } = usePulse();

  return (
    <section>
      <SectionHeader
        title="Pulso do mercado"
        hint="Dados e leitura são apresentados separadamente"
      />
      <Card>
        {isError ? (
          <ErrorState error={error} onRetry={() => refetch()} />
        ) : isLoading ? (
          <LoadingCard rows={2} />
        ) : !data || data.data.length === 0 ? (
          <EmptyState message="Sem dados de mercado suficientes para o pulso. Clique em Atualizar dados." />
        ) : (
          <div className="grid gap-0 md:grid-cols-[1fr_1.1fr]">
            <div className="border-b border-border-subtle p-4 md:border-b-0 md:border-r">
              <p className="mb-3 text-[10px] font-semibold uppercase tracking-wider text-muted">
                Dados
              </p>
              <ul className="space-y-2.5">
                {data.data.map((d) => (
                  <li key={d.label} className="flex items-baseline justify-between gap-3">
                    <span className="text-[13px] text-secondary">{d.label}</span>
                    <span className="text-right">
                      <span className="text-[13px] font-medium text-primary">{d.value}</span>
                      <span className="block text-[11px] text-muted">{d.basis}</span>
                    </span>
                  </li>
                ))}
              </ul>
            </div>
            <div className="p-4">
              <p className="mb-3 text-[10px] font-semibold uppercase tracking-wider text-muted">
                Leitura {data.reading ? "" : "(sem base suficiente)"}
              </p>
              {data.reading ? (
                <p className="text-[14px] leading-relaxed text-primary">{data.reading}</p>
              ) : (
                <p className="text-[13px] text-muted">
                  Nenhuma regra atingiu o limiar para uma leitura. Apenas os dados são exibidos.
                </p>
              )}
              <p className="mt-4 text-[10px] text-muted">
                Regras: {data.rules_applied.join(" · ") || "—"} · metodologia {data.methodology_version}
                {data.as_of && ` · ref. ${fmtDate(data.as_of)}`}
              </p>
            </div>
          </div>
        )}
      </Card>
    </section>
  );
}
