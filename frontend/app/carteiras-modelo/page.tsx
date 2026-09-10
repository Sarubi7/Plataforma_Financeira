import { OptimalPortfolioView } from "@/components/carteiras-modelo/OptimalPortfolioView";

export const metadata = { title: "Carteira Quantitativa · PIF" };

export default function CarteirasModeloPage() {
  return (
    <div className="space-y-5">
      <header>
        <h1 className="text-xl font-semibold tracking-tight">Carteira Quantitativa Ótima</h1>
        <p className="text-[13px] text-muted">
          Combinação de risco-retorno (máxima razão de Sharpe) sobre um conjunto pré-filtrado por
          análise fundamentalista — 10 a 15 ativos, com metodologia exposta.
        </p>
      </header>
      <OptimalPortfolioView />
    </div>
  );
}
