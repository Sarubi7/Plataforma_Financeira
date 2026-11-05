import { Suspense } from "react";

import { PortfolioComparison } from "@/components/carteira/PortfolioComparison";

export const metadata = { title: "Comparar Carteiras · PIF" };

export default function CompararCarteirasPage() {
  return (
    <div className="space-y-5">
      <header>
        <h1 className="text-xl font-semibold tracking-tight">Comparar Carteiras</h1>
        <p className="text-[13px] text-muted">
          Resultado e risco das suas carteiras lado a lado — volatilidade, Sharpe, drawdown,
          concentração e sobreposição, com a metodologia exposta.
        </p>
      </header>
      <Suspense>
        <PortfolioComparison />
      </Suspense>
    </div>
  );
}
