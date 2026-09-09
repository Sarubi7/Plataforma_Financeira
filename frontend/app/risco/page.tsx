"use client";

import Link from "next/link";
import { useState } from "react";

import { usePortfolios } from "@/lib/hooks";
import { RiskCenter } from "@/components/risco/RiskCenter";
import { Card } from "@/components/ui/primitives";
import { EmptyState } from "@/components/ui/states";

export default function RiscoPage() {
  const { data: portfolios, isLoading } = usePortfolios();
  const [selected, setSelected] = useState<number | null>(null);

  const fallback = portfolios?.find((p) => p.is_default)?.id ?? portfolios?.[0]?.id ?? null;
  const pid = selected ?? fallback;
  const setPid = setSelected;

  return (
    <div className="space-y-5">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">Risk Center</h1>
          <p className="text-[13px] text-muted">
            Volatilidade, Sharpe, drawdown, concentração e correlação da carteira — com metodologia
            exposta.
          </p>
        </div>
        {portfolios && portfolios.length > 1 && pid != null && (
          <select
            value={pid}
            onChange={(e) => setPid(Number(e.target.value))}
            className="rounded-md border border-border-subtle bg-inset px-3 py-2 text-[14px]"
          >
            {portfolios.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
        )}
      </header>

      {!isLoading && (!portfolios || portfolios.length === 0) ? (
        <Card>
          <EmptyState
            message="Crie uma carteira para ver a análise de risco."
          />
          <p className="pb-4 text-center text-[12px]">
            <Link href="/carteira" className="text-accent hover:underline">
              Ir para Minha Carteira →
            </Link>
          </p>
        </Card>
      ) : pid != null ? (
        <RiskCenter portfolioId={pid} />
      ) : null}
    </div>
  );
}
