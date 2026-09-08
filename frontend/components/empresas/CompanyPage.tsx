"use client";

import Link from "next/link";
import { useState } from "react";

import { clsx } from "clsx";

import {
  useCompanyFundamentals,
  useCompanyOverview,
  useCompanyValuation,
} from "@/lib/hooks";
import { fmtChangePct, fmtCompact, fmtMetric, fmtPrice } from "@/lib/format";
import type { MetricGroup, MetricValue } from "@/lib/types";
import { Card } from "@/components/ui/primitives";
import { DataStatusBadge } from "@/components/ui/DataStatusBadge";
import { ErrorState, LoadingCard } from "@/components/ui/states";
import { FinancialHistoryChart } from "./FinancialHistoryChart";
import { ScorePanel } from "./ScorePanel";
import { SnapshotBands } from "./SnapshotBands";

function sourceLabel(key: string | undefined): string {
  if (key === "internal_calc") return "Cálculo próprio · CVM (dados oficiais)";
  if (key === "fundamentus") return "Fundamentus (metodologia da fonte)";
  return key ?? "—";
}

const TABS = ["Visão Geral", "Fundamentos", "Valuation", "Técnico"] as const;
type Tab = (typeof TABS)[number];

function MetricCell({ m }: { m: MetricValue }) {
  return (
    <div className="rounded-md bg-surface-2/40 p-2.5">
      <p className="text-[11px] text-muted">{m.label}</p>
      <p className="tnum text-[15px] font-medium text-primary">{fmtMetric(m.value, m.unit)}</p>
    </div>
  );
}

function MetricGroupCard({ g }: { g: MetricGroup }) {
  return (
    <Card className="p-4">
      <p className="mb-3 text-[10px] font-semibold uppercase tracking-wider text-muted">{g.title}</p>
      <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
        {g.metrics.map((m) => (
          <MetricCell key={m.key} m={m} />
        ))}
      </div>
    </Card>
  );
}

export function CompanyPage({ ticker }: { ticker: string }) {
  const [tab, setTab] = useState<Tab>("Visão Geral");
  const ov = useCompanyOverview(ticker);
  const fund = useCompanyFundamentals(ticker);
  const val = useCompanyValuation(ticker);

  if (ov.isLoading) return <LoadingCard rows={6} />;
  if (ov.isError || !ov.data)
    return (
      <Card>
        <ErrorState error={ov.error} onRetry={() => ov.refetch()} />
      </Card>
    );

  const o = ov.data;

  return (
    <div className="space-y-5">
      <Link href="/empresas" className="text-[12px] text-muted hover:text-secondary">
        ← Empresas
      </Link>

      {/* Header */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">
            {o.ticker} <span className="text-base font-normal text-muted">· {o.name}</span>
          </h1>
          <p className="text-[13px] text-muted">
            {o.sector ?? "—"}
            {o.subsector ? ` · ${o.subsector}` : ""}
          </p>
        </div>
        <div className="text-right">
          <p className="tnum text-2xl font-semibold text-primary">{fmtPrice(o.price)}</p>
          <p
            className={clsx(
              "tnum text-[13px]",
              o.change_pct == null ? "text-muted" : o.change_pct >= 0 ? "text-pos" : "text-neg",
            )}
          >
            {fmtChangePct(o.change_pct)} no dia
          </p>
          <DataStatusBadge
            source={o.price_source}
            asOf={o.price_as_of}
            confidence={o.price ? "high" : "unavailable"}
          />
        </div>
      </div>

      <div className="grid gap-3 sm:grid-cols-3">
        <Card className="p-3">
          <p className="text-[11px] text-muted">Valor de mercado</p>
          <p className="tnum text-[15px] font-medium">
            {o.market_cap ? `R$ ${fmtCompact(o.market_cap)}` : "—"}
          </p>
        </Card>
        <Card className="p-3">
          <p className="text-[11px] text-muted">Mín. / Máx. 52 semanas</p>
          <p className="tnum text-[15px] font-medium">
            {o.week52_low ? fmtPrice(o.week52_low) : "—"} — {o.week52_high ? fmtPrice(o.week52_high) : "—"}
          </p>
        </Card>
        <Card className="p-3">
          <p className="text-[11px] text-muted">Fundamentos</p>
          <p className="text-[13px]">
            {sourceLabel(o.fundamentals_source?.key)}
            <span className="text-muted"> · {o.fundamentals_as_of ?? "s/ data"}</span>
          </p>
        </Card>
      </div>

      {/* Tabs */}
      <div className="flex gap-1 border-b border-border-subtle">
        {TABS.map((t) => (
          <button
            key={t}
            onClick={() => setTab(t)}
            className={clsx(
              "-mb-px border-b-2 px-3 py-2 text-[13px]",
              tab === t
                ? "border-accent text-primary"
                : "border-transparent text-muted hover:text-secondary",
            )}
          >
            {t}
          </button>
        ))}
      </div>

      {tab === "Visão Geral" && (
        <div className="space-y-4">
          <Card className="p-4">
            <p className="mb-3 text-[10px] font-semibold uppercase tracking-wider text-muted">
              Company Snapshot
            </p>
            <SnapshotBands bands={o.snapshot} />
          </Card>
          {o.key_metrics.length > 0 && (
            <Card className="p-4">
              <p className="mb-3 text-[10px] font-semibold uppercase tracking-wider text-muted">
                Indicadores principais
              </p>
              <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
                {o.key_metrics.map((m) => (
                  <MetricCell key={m.key} m={m} />
                ))}
              </div>
            </Card>
          )}
          <ScorePanel ticker={ticker} />
        </div>
      )}

      {tab === "Fundamentos" && (
        <div className="space-y-3">
          {fund.isLoading ? (
            <LoadingCard rows={5} />
          ) : fund.isError || !fund.data ? (
            <Card className="p-6 text-center text-[13px] text-muted">
              Sem fundamentos para este ativo ainda.
            </Card>
          ) : (
            <>
              <FinancialHistoryChart ticker={ticker} />
              {fund.data.note && (
                <p className="rounded-md border border-border-subtle bg-surface-2/40 p-3 text-[12px] text-secondary">
                  {fund.data.note}
                </p>
              )}
              {fund.data.groups.map((g) => (
                <MetricGroupCard key={g.title} g={g} />
              ))}
              <p className="text-[10px] text-muted">
                Fonte: {sourceLabel(fund.data.source.key)} · {fund.data.as_of ?? "s/ data"} ·
                confiança {fund.data.confidence}
              </p>
            </>
          )}
        </div>
      )}

      {tab === "Valuation" && (
        <div className="space-y-3">
          {val.isLoading ? (
            <LoadingCard rows={3} />
          ) : val.isError || !val.data ? (
            <Card className="p-6 text-center text-[13px] text-muted">
              Sem dados de valuation ainda.
            </Card>
          ) : (
            <>
              <Card className="p-4">
                <p className="mb-3 text-[10px] font-semibold uppercase tracking-wider text-muted">
                  Múltiplos
                </p>
                <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
                  {val.data.multiples.map((m) => (
                    <MetricCell key={m.key} m={m} />
                  ))}
                </div>
              </Card>
              {val.data.note && <p className="text-[11px] text-muted">{val.data.note}</p>}
            </>
          )}
        </div>
      )}

      {tab === "Técnico" && (
        <Card className="p-6 text-center">
          <p className="text-2xl">∿</p>
          <p className="mt-2 text-[13px] text-secondary">
            Gráfico de preço interativo + médias móveis, RSI e MACD chegam na <strong>Fase 3</strong>{" "}
            (Análise Técnica).
          </p>
        </Card>
      )}

      <p className="border-t border-border-subtle pt-4 text-[11px] leading-relaxed text-muted">
        Conteúdo informacional. Não constitui recomendação de investimento. Indicadores marcados como
        Fundamentus seguem a metodologia da fonte.
      </p>
    </div>
  );
}
