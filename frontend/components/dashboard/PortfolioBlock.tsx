"use client";

import Link from "next/link";

import { usePortfolioDefault } from "@/lib/hooks";
import { fmtPrice } from "@/lib/format";
import { Card, Delta } from "@/components/ui/primitives";
import { ComingSoon } from "./ComingSoon";

export function PortfolioBlock() {
  const { data, isLoading, isError } = usePortfolioDefault();

  if (isLoading) return <div className="skeleton h-40 rounded-[var(--radius-card)]" />;

  if (isError || !data) {
    return (
      <Card className="flex flex-col gap-2 p-4">
        <span className="text-[13px] font-medium text-secondary">Minha Carteira</span>
        <p className="text-[12px] text-muted">
          Você ainda não tem uma carteira.{" "}
          <Link href="/carteira" className="text-accent hover:underline">
            Criar carteira →
          </Link>
        </p>
      </Card>
    );
  }

  return (
    <Card className="flex flex-col gap-3 p-4">
      <div className="flex items-center justify-between">
        <span className="text-[13px] font-medium text-secondary">{data.name}</span>
        <Link href={`/carteira/${data.id}`} className="text-[12px] text-accent hover:underline">
          ver carteira →
        </Link>
      </div>
      <div className="grid grid-cols-2 gap-3">
        <div>
          <p className="text-[11px] text-muted">Patrimônio</p>
          <p className="tnum text-lg font-semibold text-primary">{fmtPrice(data.total_value)}</p>
        </div>
        <div>
          <p className="text-[11px] text-muted">Resultado</p>
          <p className="tnum text-lg font-semibold">
            <Delta value={data.result_pct} />
          </p>
        </div>
        <div>
          <p className="text-[11px] text-muted">Ativos</p>
          <p className="tnum text-[15px]">{data.n_assets}</p>
        </div>
        <div>
          <p className="text-[11px] text-muted">Resultado (R$)</p>
          <p className="tnum text-[15px]">
            {data.result_abs != null ? fmtPrice(data.result_abs) : "—"}
          </p>
        </div>
      </div>
      <p className="text-[10px] text-muted">
        Volatilidade, Sharpe e drawdown chegam no Risk Center (Fase 5).
      </p>
    </Card>
  );
}

export { ComingSoon };
