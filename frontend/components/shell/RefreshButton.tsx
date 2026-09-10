"use client";

import { clsx } from "clsx";

import { useDataStatus, useRefresh } from "@/lib/hooks";
import { fmtDateTime } from "@/lib/format";

export function RefreshButton() {
  const refresh = useRefresh();
  const { data: status } = useDataStatus();
  const busy = refresh.running;

  const lastSuccess = status
    ?.map((s) => s.last_success)
    .filter(Boolean)
    .sort()
    .at(-1);

  return (
    <div className="flex items-center gap-3">
      <div className="hidden text-right text-[11px] leading-tight text-muted sm:block">
        <div>última atualização</div>
        <div className="tnum text-secondary">{fmtDateTime(lastSuccess)}</div>
      </div>
      <button
        onClick={() => refresh.start()}
        disabled={busy}
        title={busy ? "Atualização em andamento (roda em segundo plano)" : undefined}
        className={clsx(
          "flex items-center gap-2 rounded-md border border-border-subtle bg-surface-2 px-3 py-1.5 text-[13px] font-medium transition-colors",
          busy
            ? "text-muted"
            : "text-secondary hover:border-border-strong hover:text-primary",
        )}
      >
        <span className={clsx("text-base leading-none", busy && "animate-spin")}>⟳</span>
        {busy ? "Atualizando…" : "Atualizar dados"}
      </button>
    </div>
  );
}
