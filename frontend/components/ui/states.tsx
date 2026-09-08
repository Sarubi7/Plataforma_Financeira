import { clsx } from "clsx";

import { ApiError } from "@/lib/api";

export function Skeleton({ className }: { className?: string }) {
  return <div className={clsx("skeleton rounded-md", className)} />;
}

export function LoadingCard({ rows = 3 }: { rows?: number }) {
  return (
    <div className="space-y-2 p-4">
      <Skeleton className="h-4 w-1/3" />
      {Array.from({ length: rows }).map((_, i) => (
        <Skeleton key={i} className="h-9 w-full" />
      ))}
    </div>
  );
}

export function EmptyState({ message }: { message: string }) {
  return (
    <div className="grid place-items-center gap-1 p-8 text-center">
      <span className="text-2xl text-muted">◌</span>
      <p className="text-[13px] text-secondary">{message}</p>
    </div>
  );
}

export function ErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const msg =
    error instanceof ApiError
      ? error.status === 0
        ? "A API não respondeu. Verifique se o backend está rodando em localhost:8000."
        : error.message
      : "Erro ao carregar os dados.";
  return (
    <div className="grid place-items-center gap-2 p-8 text-center">
      <span className="text-2xl text-neg">⚠</span>
      <p className="max-w-sm text-[13px] text-secondary">{msg}</p>
      {onRetry && (
        <button
          onClick={onRetry}
          className="rounded border border-border-subtle px-3 py-1 text-[12px] text-secondary hover:text-primary"
        >
          Tentar novamente
        </button>
      )}
    </div>
  );
}

export function StaleBanner({ asOf }: { asOf: string | null }) {
  return (
    <div className="flex items-center gap-2 border-b border-[var(--warn-bg)] bg-[var(--warn-bg)] px-4 py-1.5 text-[11px] text-warn">
      <span>⚠</span>
      Dados de {asOf ?? "data desconhecida"} — não foi possível atualizar.
    </div>
  );
}
