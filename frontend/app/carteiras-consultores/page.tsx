import { ExternalPortfolioImporter } from "@/components/carteiras-consultores/ExternalPortfolioImporter";

export const metadata = { title: "Carteiras de Consultores · PIF" };

export default function CarteirasConsultoresPage() {
  return (
    <div className="space-y-5">
      <header>
        <h1 className="text-xl font-semibold tracking-tight">Carteiras de Consultores</h1>
        <p className="text-[13px] text-muted">
          Importe carteiras recomendadas de corretoras/casas de análise publicadas em agregadores
          públicos (Mais Retorno, Suno etc.) e compare o desempenho com a sua carteira e com a
          Carteira Quantitativa Ótima.
        </p>
      </header>
      <ExternalPortfolioImporter />
    </div>
  );
}
