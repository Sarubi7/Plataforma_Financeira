import { Screener } from "@/components/empresas/Screener";

export const metadata = { title: "Screener — PIF" };

export default function ScreenerPage() {
  return (
    <div className="space-y-5">
      <header>
        <h1 className="text-xl font-semibold tracking-tight">Screener</h1>
        <p className="text-[13px] text-muted">
          Combine critérios quantitativos e ordene o resultado. Sem recomendação — apenas filtro.
        </p>
      </header>
      <Screener />
    </div>
  );
}
