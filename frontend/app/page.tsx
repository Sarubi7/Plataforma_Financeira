import { ComingSoon } from "@/components/dashboard/ComingSoon";
import { MarketMap } from "@/components/dashboard/MarketMap";
import { MarketOverview } from "@/components/dashboard/MarketOverview";
import { MarketPulse } from "@/components/dashboard/MarketPulse";
import { TopMovers } from "@/components/dashboard/TopMovers";
import { WhatChanged } from "@/components/dashboard/WhatChanged";

export default function DashboardPage() {
  return (
    <div className="space-y-8">
      <header>
        <h1 className="text-xl font-semibold tracking-tight">Financial Intelligence Dashboard</h1>
        <p className="text-[13px] text-muted">
          Como está o mercado, o que mudou e onde estão os riscos.
        </p>
      </header>

      <MarketOverview />
      <MarketPulse />
      <MarketMap />

      <div className="grid gap-8 lg:grid-cols-2">
        <WhatChanged />
        <section>
          <h2 className="mb-3 text-[15px] font-semibold tracking-tight">Sua carteira e riscos</h2>
          <div className="grid gap-3">
            <ComingSoon
              title="Minha Carteira"
              phase="Fase 4"
              description="Patrimônio, resultado, rentabilidade vs. IBOV e CDI, composição por ativo e setor."
            />
            <ComingSoon
              title="Alertas de Risco"
              phase="Fase 5"
              description="Concentração, volatilidade e exposição setorial da sua carteira — com o motivo de cada alerta."
            />
          </div>
        </section>
      </div>

      <TopMovers />

      <p className="border-t border-border-subtle pt-4 text-[11px] leading-relaxed text-muted">
        Conteúdo informacional, gerado a partir de fontes públicas e cálculos próprios. Não
        constitui recomendação de investimento nem consultoria de valores mobiliários. Sempre
        confira fonte e data de cada dado.
      </p>
    </div>
  );
}
