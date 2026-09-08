import { clsx } from "clsx";

import type { Confidence, SourceRef } from "@/lib/types";
import { fmtDate, fmtDateTime } from "@/lib/format";

export function DataStatusBadge({
  source,
  asOf,
  fetchedAt,
  confidence,
  stale,
  className,
}: {
  source?: SourceRef | null;
  asOf?: string | null;
  fetchedAt?: string | null;
  confidence?: Confidence;
  stale?: boolean;
  className?: string;
}) {
  if (!source || confidence === "unavailable") {
    return (
      <span className={clsx("text-[10px] text-muted", className)}>dado não disponível</span>
    );
  }
  return (
    <span
      className={clsx("group relative inline-flex items-center gap-1 text-[10px] text-muted", className)}
      title={`Fonte: ${source.name}\nReferência: ${fmtDate(asOf)}\nColetado: ${fmtDateTime(fetchedAt)}`}
    >
      {stale && <span className="text-warn">⚠</span>}
      <span>{source.name}</span>
      <span>·</span>
      <span className="tnum">{fmtDate(asOf)}</span>
      {source.official && (
        <span className="rounded bg-surface-2 px-1 text-[8px] uppercase text-secondary">oficial</span>
      )}
      {confidence && confidence !== "high" && (
        <span className="text-warn">({confidence === "medium" ? "confiança média" : "confiança baixa"})</span>
      )}
    </span>
  );
}
