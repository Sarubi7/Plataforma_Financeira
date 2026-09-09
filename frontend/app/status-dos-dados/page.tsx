"use client";

import { clsx } from "clsx";

import { useDataStatus } from "@/lib/hooks";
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

  return (
    <div className="space-y-4">
      <header>
        <h1 className="text-xl font-semibold tracking-tight">Status dos dados</h1>
        <p className="text-[13px] text-muted">
          Última execução de cada rotina de coleta. Transparência sobre o que está atualizado.
        </p>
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
