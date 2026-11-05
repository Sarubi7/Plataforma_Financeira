"use client";

import Link from "next/link";
import { useEffect, useRef } from "react";

import { useOptimalBenchmark, usePortfolioDefault, useSyncOptimalBenchmark } from "@/lib/hooks";
import { fmtPrice } from "@/lib/format";
import { Card, Delta } from "@/components/ui/primitives";

export function OptimalBenchmarkBlock() {
  const sync = useSyncOptimalBenchmark();
  const { data, isLoading, isError } = useOptimalBenchmark();
  const myDefault = usePortfolioDefault();
  const synced = useRef(false);

  useEffect(() => {
    if (!synced.current) {
      synced.current = true;
      sync.mutate();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const compareHref =
    data && myDefault.data && myDefault.data.id !== data.id
      ? `/comparar-carteiras?ids=${myDefault.data.id},${data.id}`
      : "/comparar-carteiras";

  if (isLoading && !data) return <div className="skeleton h-40 rounded-[var(--radius-card)]" />;

  if ((isError || !data) && !sync.isPending) {
    return (
      <Card className="flex flex-col gap-2 p-4">
        <span className="text-[13px] font-medium text-secondary">Carteira Ótima (modelo)</span>
        <p className="text-[12px] text-muted">
          Ainda sem dados suficientes para montar a carteira ótima.{" "}
          <Link href="/carteiras-modelo" className="text-accent hover:underline">
            ver detalhes →
          </Link>
        </p>
      </Card>
    );
  }
  if (!data) return <div className="skeleton h-40 rounded-[var(--radius-card)]" />;

  return (
    <Card className="flex flex-col gap-3 p-4">
      <div className="flex items-center justify-between">
        <span className="text-[13px] font-medium text-secondary">
          Carteira Ótima (modelo)
          {sync.isPending && <span className="ml-1.5 text-[10px] text-muted">recalculando…</span>}
        </span>
        <Link href="/carteiras-modelo" className="text-[12px] text-accent hover:underline">
          ver carteira →
        </Link>
      </div>
      <div className="grid grid-cols-2 gap-3">
        <div>
          <p className="text-[11px] text-muted">Patrimônio (ref.)</p>
          <p className="tnum text-lg font-semibold text-primary">{fmtPrice(data.total_value)}</p>
        </div>
        <div>
          <p className="text-[11px] text-muted">Resultado desde o rebalanceio</p>
          <p className="tnum text-lg font-semibold">
            <Delta value={data.result_pct} />
          </p>
        </div>
        <div>
          <p className="text-[11px] text-muted">Ativos</p>
          <p className="tnum text-[15px]">{data.n_assets}</p>
        </div>
        <div>
          <p className="text-[11px] text-muted">Rebalanceada em</p>
          <p className="text-[13px]">{data.as_of ?? "—"}</p>
        </div>
      </div>
      <p className="text-[10px] leading-relaxed text-muted">
        Máxima razão de Sharpe sobre 2 a 5 anos de histórico (o máximo disponível), recalculada
        sempre que você abre a plataforma. Não é recomendação de investimento.{" "}
        <Link href={compareHref} className="text-accent hover:underline">
          Comparar com minha carteira →
        </Link>
      </p>
    </Card>
  );
}
