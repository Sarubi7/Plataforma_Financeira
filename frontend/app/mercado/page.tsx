import { MarketBoard } from "@/components/mercado/MarketBoard";

export const metadata = { title: "Mercado — PIF" };

export default function MercadoPage() {
  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-xl font-semibold tracking-tight">Mercado</h1>
        <p className="text-[13px] text-muted">
          Índices, câmbio e macro do Brasil e do exterior. Clique num indicador para ver o histórico.
        </p>
      </header>
      <MarketBoard />
    </div>
  );
}
