"use client";

import { useMemo, useState } from "react";

import { useAssets } from "@/lib/hooks";
import { TechnicalView } from "@/components/tecnico/TechnicalView";

export default function TecnicoPage() {
  const { data } = useAssets("?limit=500");
  const [ticker, setTicker] = useState("PETR4");

  const options = useMemo(
    () => (data?.items ?? []).filter((r) => r.price != null).map((r) => r.ticker),
    [data],
  );

  return (
    <div className="space-y-5">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">Análise Técnica</h1>
          <p className="text-[13px] text-muted">
            Gráfico de preço, médias móveis, RSI e MACD — indicadores calculados internamente.
          </p>
        </div>
        <select
          value={ticker}
          onChange={(e) => setTicker(e.target.value)}
          className="rounded-md border border-border-subtle bg-inset px-3 py-2 text-[14px]"
        >
          {options.map((t) => (
            <option key={t}>{t}</option>
          ))}
        </select>
      </header>
      <TechnicalView ticker={ticker} />
    </div>
  );
}
