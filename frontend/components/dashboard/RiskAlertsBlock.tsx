"use client";

import Link from "next/link";

import { usePortfolioDefault, usePortfolioRisk } from "@/lib/hooks";
import { Card } from "@/components/ui/primitives";

export function RiskAlertsBlock() {
  const { data: pf } = usePortfolioDefault();
  const { data: risk, isLoading } = usePortfolioRisk(pf?.id ?? 0, 252);

  if (!pf) {
    return (
      <Card className="p-4">
        <span className="text-[13px] font-medium text-secondary">Alertas de Risco</span>
        <p className="mt-1 text-[12px] text-muted">Crie uma carteira para ver os alertas de risco.</p>
      </Card>
    );
  }

  return (
    <Card className="p-4">
      <div className="flex items-center justify-between">
        <span className="text-[13px] font-medium text-secondary">Alertas de Risco</span>
        <Link href="/risco" className="text-[12px] text-accent hover:underline">
          Risk Center →
        </Link>
      </div>
      {isLoading ? (
        <p className="mt-2 text-[12px] text-muted">calculando…</p>
      ) : !risk || !risk.data_sufficient ? (
        <p className="mt-2 text-[12px] text-muted">
          {risk?.note ?? "Sem histórico suficiente para a análise de risco."}
        </p>
      ) : risk.alerts.length === 0 ? (
        <p className="mt-2 text-[12px] text-muted">
          Nenhum alerta. Volatilidade {risk.volatility_annual_pct?.toFixed(0)}% a.a., HHI{" "}
          {risk.concentration?.hhi.toFixed(2)}.
        </p>
      ) : (
        <ul className="mt-2 space-y-2">
          {risk.alerts.slice(0, 4).map((a, i) => (
            <li key={i} className="text-[12px]">
              <span className="font-medium text-warn">⚠ {a.title}</span>
              <span className="block text-muted">{a.detail}</span>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}
