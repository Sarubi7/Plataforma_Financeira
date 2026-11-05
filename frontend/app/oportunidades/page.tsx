import { OpportunityMatrixView } from "@/components/oportunidades/OpportunityMatrixView";

export const metadata = { title: "Matriz de Oportunidades · PIF" };

export default function OportunidadesPage() {
  return (
    <div className="space-y-5">
      <header>
        <h1 className="text-xl font-semibold tracking-tight">Matriz de Oportunidades</h1>
        <p className="text-[13px] text-muted">
          Cruza valor justo, consenso de analistas, presença nas carteiras monitoradas e
          Fundamental Score — para achar ativos descontados com fundamentos sólidos, não só
          ações baratas.
        </p>
      </header>
      <OpportunityMatrixView />
    </div>
  );
}
