"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { api } from "@/lib/api";
import { useDeletePortfolio, usePortfolios } from "@/lib/hooks";
import { fmtPrice } from "@/lib/format";
import { Card, Delta } from "@/components/ui/primitives";
import { EmptyState, ErrorState, LoadingCard } from "@/components/ui/states";

export default function CarteiraPage() {
  const { data, isLoading, isError, error, refetch } = usePortfolios();
  const router = useRouter();
  const [name, setName] = useState("");
  const [creating, setCreating] = useState(false);
  const [confirmId, setConfirmId] = useState<number | null>(null);
  const deleteMutation = useDeletePortfolio();

  async function create() {
    if (!name.trim()) return;
    setCreating(true);
    try {
      const p = await api.createPortfolio(name.trim());
      router.push(`/carteira/${p.id}`);
    } finally {
      setCreating(false);
    }
  }

  function remove(id: number) {
    deleteMutation.mutate(id, { onSettled: () => setConfirmId(null) });
  }

  return (
    <div className="space-y-5">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">Minha Carteira</h1>
          <p className="text-[13px] text-muted">
            Crie carteiras, adicione posições e acompanhe patrimônio, resultado e composição.
          </p>
        </div>
        <Link
          href="/comparar-carteiras"
          className="rounded-md border border-border-subtle bg-surface-2 px-3 py-1.5 text-[13px] font-medium text-secondary hover:border-border-strong hover:text-primary"
        >
          ⇆ Comparar carteiras
        </Link>
      </header>

      <Card className="flex flex-wrap items-end gap-3 p-4">
        <label className="flex flex-col gap-1">
          <span className="text-[10px] uppercase text-muted">Nova carteira</span>
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && create()}
            placeholder="Ex.: Principal, Dividendos…"
            className="w-64 rounded-md border border-border-subtle bg-inset px-3 py-1.5 text-[13px]"
          />
        </label>
        <button
          onClick={create}
          disabled={creating || !name.trim()}
          className="rounded-md bg-accent px-3 py-1.5 text-[13px] font-medium text-white disabled:opacity-60"
        >
          Criar
        </button>
      </Card>

      {isError ? (
        <Card>
          <ErrorState error={error} onRetry={() => refetch()} />
        </Card>
      ) : isLoading ? (
        <LoadingCard rows={3} />
      ) : !data || data.length === 0 ? (
        <Card>
          <EmptyState message="Nenhuma carteira ainda. Crie a primeira acima." />
        </Card>
      ) : (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {data.map((p) => (
            <Card key={p.id} className="relative p-4 transition-colors hover:border-border-strong">
              {confirmId === p.id ? (
                <div className="flex h-full flex-col justify-between gap-2">
                  <p className="text-[12px] text-secondary">
                    Excluir <span className="font-medium text-primary">{p.name}</span>? Essa ação
                    não pode ser desfeita.
                    {p.is_model_benchmark && " Ela é recriada automaticamente na próxima sincronização."}
                  </p>
                  {deleteMutation.isError && (
                    <p className="text-[11px] text-neg">
                      Falha ao excluir: {(deleteMutation.error as Error)?.message ?? "erro desconhecido"}
                    </p>
                  )}
                  <div className="flex gap-2">
                    <button
                      onClick={() => remove(p.id)}
                      disabled={deleteMutation.isPending}
                      className="rounded-md bg-neg px-2.5 py-1 text-[12px] font-medium text-white disabled:opacity-60"
                    >
                      {deleteMutation.isPending ? "Excluindo…" : "Confirmar exclusão"}
                    </button>
                    <button
                      onClick={() => setConfirmId(null)}
                      disabled={deleteMutation.isPending}
                      className="rounded-md border border-border-subtle px-2.5 py-1 text-[12px] text-secondary hover:text-primary"
                    >
                      Cancelar
                    </button>
                  </div>
                </div>
              ) : (
                <>
                  <button
                    onClick={(e) => {
                      e.preventDefault();
                      e.stopPropagation();
                      setConfirmId(p.id);
                    }}
                    title="Excluir carteira"
                    className="absolute right-2 top-2 rounded-md p-1 text-[12px] text-muted hover:bg-surface-2 hover:text-neg"
                  >
                    ✕
                  </button>
                  <Link href={`/carteira/${p.id}`} className="block">
                    <div className="flex items-center justify-between pr-5">
                      <span className="text-[14px] font-medium text-primary">{p.name}</span>
                      <span className="flex gap-1">
                        {p.is_default && (
                          <span className="rounded bg-surface-2 px-1.5 py-0.5 text-[9px] uppercase text-muted">
                            padrão
                          </span>
                        )}
                        {p.is_model_benchmark && (
                          <span className="rounded bg-surface-2 px-1.5 py-0.5 text-[9px] uppercase text-muted">
                            modelo
                          </span>
                        )}
                        {p.is_external_reference && (
                          <span className="rounded bg-surface-2 px-1.5 py-0.5 text-[9px] uppercase text-muted">
                            consultor
                          </span>
                        )}
                      </span>
                    </div>
                    <p className="tnum mt-2 text-lg font-semibold">{fmtPrice(p.total_value)}</p>
                    <p className="text-[12px] text-muted">
                      {p.n_assets} {p.n_assets === 1 ? "ativo" : "ativos"} ·{" "}
                      <Delta value={p.result_pct} />
                    </p>
                    {p.is_model_benchmark && (
                      <p className="mt-1 text-[10px] text-muted">
                        Rebalanceada automaticamente — recalculada a cada abertura da plataforma.
                      </p>
                    )}
                  </Link>
                </>
              )}
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
