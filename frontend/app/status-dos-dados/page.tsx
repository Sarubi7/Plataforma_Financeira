"use client";

import { clsx } from "clsx";

import { useDataStatus, useFullRefresh } from "@/lib/hooks";
import { fmtDateTime } from "@/lib/format";
import { Card } from "@/components/ui/primitives";
import { EmptyState, ErrorState, LoadingCard } from "@/components/ui/states";

const LABEL: Record<string, string> = {
  macro: "Macro (Selic, CDI, câmbio, IPCA)",
  market_index: "Índices e commodities",
  prices: "Preços de ativos",
  asset_info: "Valor de mercado (Yahoo)",
  fundamentals: "Fundamentos (Fundamentus)",
  fundamentals_cvm: "Fundamentos oficiais (CVM)",
  fii_fundamentals: "Fundamentos de FIIs",
  company_valuation: "Valor justo (Graham, DCF, múltiplos)",
  analyst_consensus: "Consenso de analistas",
  yahoo_fundamentals: "Dividend Yield de BDR/ETF (Yahoo)",
};

function StatusTag({ status }: { status: string }) {
  return (
    <span
      className={clsx(
        "rounded px-1.5 py-0.5 text-[10px] font-medium uppercase",
        status === "SUCCESS" && "bg-[var(--pos-bg)] text-pos",
        status === "PARTIAL" && "bg-[var(--warn-bg)] text-warn",
        status === "FAILED" && "bg-[var(--neg-bg)] text-neg",
        !["SUCCESS", "PARTIAL", "FAILED"].includes(status) && "bg-surface-2 text-muted",
      )}
    >
      {status === "SUCCESS"
        ? "atualizado"
        : status === "PARTIAL"
          ? "parcial"
          : status === "FAILED"
            ? "falha"
            : status.toLowerCase()}
    </span>
  );
}

export default function DataStatusPage() {
  const { data, isLoading, isError, error, refetch } = useDataStatus();
  const fullRefresh = useFullRefresh();

  return (
    <div className="space-y-4">
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">Status dos dados</h1>
          <p className="text-[13px] text-muted">
            Última execução de cada rotina de coleta. Transparência sobre o que está atualizado.
          </p>
        </div>
        <div className="text-right">
          <button
            onClick={() => fullRefresh.start()}
            disabled={fullRefresh.running}
            title="Universo, fundamentos (Fundamentus), CVM, market cap, valor justo, consenso e Dividend Yield de BDR/ETF — leva ~25-35 min"
            className={clsx(
              "flex items-center gap-2 rounded-md border px-3 py-1.5 text-[13px] font-medium transition-colors",
              fullRefresh.running
                ? "border-border-subtle text-muted"
                : "border-border-strong text-secondary hover:text-primary",
            )}
          >
            <span className={clsx("text-base leading-none", fullRefresh.running && "animate-spin")}>
              ⟳
            </span>
            {fullRefresh.running ? "Atualização completa em andamento…" : "Atualização completa"}
          </button>
          <p className="mt-1 text-[11px] text-muted">
            Fundamentos, CVM, valor justo, consenso e DY de BDR/ETF — ~25-35 min
          </p>
        </div>
      </header>

      <Card className="overflow-hidden">
        {isError ? (
          <ErrorState error={error} onRetry={() => refetch()} />
        ) : isLoading ? (
          <LoadingCard rows={4} />
        ) : !data || data.length === 0 ? (
          <EmptyState message="Nenhuma coleta registrada ainda. Clique em Atualizar dados no topo." />
        ) : (
          <table className="w-full text-[13px]">
            <thead>
              <tr className="border-b border-border-subtle text-left text-[11px] uppercase text-muted">
                <th className="px-4 py-2 font-medium">Dado</th>
                <th className="px-4 py-2 font-medium">Fonte</th>
                <th className="px-4 py-2 font-medium">Última execução</th>
                <th className="px-4 py-2 font-medium">Último sucesso</th>
                <th className="px-4 py-2 font-medium">Linhas</th>
                <th className="px-4 py-2 font-medium">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border-subtle">
              {data.map((s) => (
                <tr key={`${s.source_key}-${s.entity}`}>
                  <td className="px-4 py-2.5">{LABEL[s.entity] ?? s.entity}</td>
                  <td className="px-4 py-2.5 text-secondary">{s.source_key}</td>
                  <td className="tnum px-4 py-2.5 text-secondary">{fmtDateTime(s.last_run)}</td>
                  <td className="tnum px-4 py-2.5 text-secondary">{fmtDateTime(s.last_success)}</td>
                  <td className="tnum px-4 py-2.5 text-secondary">{s.rows_affected.toLocaleString("pt-BR")}</td>
                  <td className="px-4 py-2.5">
                    <StatusTag status={s.status} />
                    {s.error_text && (
                      <p className="mt-1 max-w-xs truncate text-[10px] text-muted" title={s.error_text}>
                        {s.error_text}
                      </p>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
    </div>
  );
}
