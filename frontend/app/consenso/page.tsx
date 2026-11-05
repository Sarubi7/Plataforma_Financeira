import { ConsensusTabs } from "@/components/consenso/ConsensusTabs";

export const metadata = { title: "Consenso de Mercado · PIF" };

export default function ConsensoPage() {
  return (
    <div className="space-y-5">
      <header>
        <h1 className="text-xl font-semibold tracking-tight">Consenso de Mercado & Preço Justo</h1>
        <p className="text-[13px] text-muted">
          Preço-alvo e recomendações de analistas (Yahoo Finance) para o universo monitorado —
          desconto/prêmio sobre o consenso, classificado por confiabilidade estatística.
        </p>
      </header>
      <ConsensusTabs />
    </div>
  );
}
