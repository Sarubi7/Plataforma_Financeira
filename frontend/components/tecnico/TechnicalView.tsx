"use client";

import { useState } from "react";

import { clsx } from "clsx";

import { useTechnical } from "@/lib/hooks";
import { fmtDate } from "@/lib/format";
import type { TechnicalReading } from "@/lib/types";
import { Card } from "@/components/ui/primitives";
import { ErrorState, LoadingCard } from "@/components/ui/states";
import { IndicatorPanels } from "./IndicatorPanels";
import { PriceChart } from "./PriceChart";

const ALL_RANGES = ["1M", "3M", "6M", "1Y", "5Y", "MAX"];

const TREND_TONE: Record<string, string> = {
  Alta: "text-pos",
  Baixa: "text-neg",
  Lateral: "text-warn",
};

function Dash({ reading }: { reading: TechnicalReading }) {
  const cards = [
    { label: "Tendência", value: reading.trend, tone: TREND_TONE[reading.trend] ?? "text-primary" },
    {
      label: "RSI (14)",
      value: reading.rsi_value == null ? "—" : `${reading.rsi_value.toFixed(0)} · ${reading.rsi_zone}`,
      tone:
        reading.rsi_zone === "sobrecomprado"
          ? "text-neg"
          : reading.rsi_zone === "sobrevendido"
            ? "text-pos"
            : "text-primary",
    },
    { label: "MACD", value: reading.macd_state, tone: "text-primary" },
    {
      label: "Preço vs. médias",
      value:
        Object.entries(reading.price_vs_sma)
          .map(([n, s]) => `${n}: ${s}`)
          .join(" · ") || "—",
      tone: "text-primary",
    },
  ];
  return (
    <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
      {cards.map((c) => (
        <Card key={c.label} className="p-3">
          <p className="text-[11px] uppercase tracking-wide text-muted">{c.label}</p>
          <p className={clsx("text-[15px] font-medium", c.tone)}>{c.value}</p>
        </Card>
      ))}
    </div>
  );
}

export function TechnicalView({ ticker }: { ticker: string }) {
  const [period, setPeriod] = useState("1Y");
  const { data, isLoading, isError, error, refetch } = useTechnical(ticker, period);

  const ranges = data?.available_ranges ?? ALL_RANGES;

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <div className="flex gap-1">
          {ALL_RANGES.map((r) => (
            <button
              key={r}
              disabled={!ranges.includes(r)}
              onClick={() => setPeriod(r)}
              className={clsx(
                "rounded px-2 py-1 text-[12px]",
                r === period
                  ? "bg-surface-2 text-primary"
                  : ranges.includes(r)
                    ? "text-muted hover:text-secondary"
                    : "cursor-not-allowed text-muted/40",
              )}
            >
              {r}
            </button>
          ))}
        </div>
        {data?.as_of && (
          <span className="text-[11px] text-muted">
            {data.source.name} · {fmtDate(data.as_of)}
          </span>
        )}
      </div>

      {isError ? (
        <Card>
          <ErrorState error={error} onRetry={() => refetch()} />
        </Card>
      ) : isLoading || !data ? (
        <LoadingCard rows={6} />
      ) : (
        <>
          <Card className="p-4">
            <PriceChart points={data.points} ticker={data.ticker} />
          </Card>

          <Card className="p-4">
            <IndicatorPanels points={data.points} />
          </Card>

          <Dash reading={data.reading} />

          <Card className="p-4">
            <p className="mb-2 text-[10px] font-semibold uppercase tracking-wider text-muted">
              Leitura técnica
            </p>
            <p className="text-[14px] leading-relaxed text-primary">{data.reading.insight}</p>
            <p className="mt-3 text-[10px] text-muted">
              Regras: {data.reading.rules.join(" · ")} · metodologia{" "}
              {data.reading.methodology_version}. Sem previsões ou recomendações.
            </p>
          </Card>
        </>
      )}
    </div>
  );
}
