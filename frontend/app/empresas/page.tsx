import { StockExplorer } from "@/components/empresas/StockExplorer";

export const metadata = { title: "Empresas — PIF" };

export default function EmpresasPage() {
  return (
    <div className="space-y-5">
      <header>
        <h1 className="text-xl font-semibold tracking-tight">Empresas</h1>
        <p className="text-[13px] text-muted">
          Explore o universo por setor, valuation e qualidade. Clique num ticker para a análise
          completa.
        </p>
      </header>
      <StockExplorer />
    </div>
  );
}
