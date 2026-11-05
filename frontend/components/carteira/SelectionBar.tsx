"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { clearAssetSelection, removeFromAssetSelection, useAssetSelection } from "@/lib/assetSelection";
import { useAddSelectionToPortfolio, useCreatePortfolioFromSelection, usePortfolios } from "@/lib/hooks";

type Mode = "new" | "existing";

/** Barra flutuante com os ativos marcados (⚐) nas telas de Consenso/Oportunidades, para
 * criar de uma vez uma carteira com todos eles ou adicioná-los a uma carteira já existente.
 * Fica visível em qualquer página que a renderize enquanto houver ao menos um ativo
 * marcado (seleção é global). */
export function SelectionBar() {
  const { items, count } = useAssetSelection();
  const router = useRouter();
  const [mode, setMode] = useState<Mode | null>(null);
  const [name, setName] = useState("");
  const { data: portfolios } = usePortfolios();
  const [targetId, setTargetId] = useState<number | "">("");
  const create = useCreatePortfolioFromSelection();
  const addTo = useAddSelectionToPortfolio();

  const existingOptions = (portfolios ?? []).filter(
    (p) => !p.is_model_benchmark && !p.is_external_reference,
  );

  if (count === 0) return null;

  async function submitNew() {
    if (!name.trim()) return;
    const p = await create.mutateAsync({ name: name.trim(), items });
    clearAssetSelection();
    setMode(null);
    setName("");
    router.push(`/carteira/${p.id}`);
  }

  async function submitExisting() {
    if (!targetId) return;
    await addTo.mutateAsync({ portfolioId: targetId, items });
    clearAssetSelection();
    setMode(null);
    setTargetId("");
    router.push(`/carteira/${targetId}`);
  }

  return (
    <div className="fixed inset-x-0 bottom-0 z-50 flex justify-center px-4 pb-4">
      <div className="w-full max-w-3xl space-y-2 rounded-lg border border-border-strong bg-surface p-3 shadow-2xl">
        <div className="flex flex-wrap items-center gap-2">
          <span className="shrink-0 text-[13px] font-medium text-primary">
            {count} {count === 1 ? "ativo marcado" : "ativos marcados"}
          </span>
          <div className="flex min-w-0 flex-1 flex-wrap gap-1.5">
            {items.map((it) => (
              <span
                key={it.ticker}
                className="flex items-center gap-1 rounded-full bg-surface-2 px-2 py-0.5 text-[11px] text-secondary"
              >
                {it.ticker}
                <button
                  onClick={() => removeFromAssetSelection(it.ticker)}
                  title="Remover da seleção"
                  className="text-muted hover:text-neg"
                >
                  ×
                </button>
              </span>
            ))}
          </div>
          <button
            onClick={() => clearAssetSelection()}
            className="shrink-0 text-[12px] text-muted hover:text-neg"
          >
            Limpar
          </button>
          {mode === null && (
            <>
              <button
                onClick={() => setMode("new")}
                className="shrink-0 rounded-md bg-accent px-3 py-1.5 text-[13px] font-medium text-white"
              >
                Criar carteira com selecionados
              </button>
              <button
                onClick={() => setMode("existing")}
                disabled={existingOptions.length === 0}
                className="shrink-0 rounded-md border border-border-strong px-3 py-1.5 text-[13px] font-medium text-primary disabled:opacity-50"
              >
                Adicionar a carteira existente
              </button>
            </>
          )}
        </div>

        {mode === "new" && (
          <div className="flex flex-wrap items-center gap-2 border-t border-border-subtle pt-2">
            <input
              autoFocus
              value={name}
              onChange={(e) => setName(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && submitNew()}
              placeholder="Nome da nova carteira"
              className="w-56 rounded-md border border-border-subtle bg-inset px-3 py-1.5 text-[13px]"
            />
            <button
              onClick={submitNew}
              disabled={create.isPending || !name.trim()}
              className="rounded-md bg-accent px-3 py-1.5 text-[13px] font-medium text-white disabled:opacity-60"
            >
              {create.isPending ? "Criando…" : "Confirmar"}
            </button>
            <button
              onClick={() => setMode(null)}
              className="text-[12px] text-muted hover:text-primary"
            >
              Cancelar
            </button>
            <span className="text-[11px] text-muted">
              Cada ativo entra com 1 cota — ajuste quantidade e preço médio depois, na página da carteira.
            </span>
            {create.isError && (
              <span className="text-[11px] text-neg">
                Falha ao criar: {(create.error as Error)?.message ?? "erro desconhecido"}
              </span>
            )}
          </div>
        )}

        {mode === "existing" && (
          <div className="flex flex-wrap items-center gap-2 border-t border-border-subtle pt-2">
            <select
              autoFocus
              value={targetId}
              onChange={(e) => setTargetId(e.target.value ? Number(e.target.value) : "")}
              className="w-56 rounded-md border border-border-subtle bg-inset px-3 py-1.5 text-[13px]"
            >
              <option value="">Selecione a carteira…</option>
              {existingOptions.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
            <button
              onClick={submitExisting}
              disabled={addTo.isPending || !targetId}
              className="rounded-md bg-accent px-3 py-1.5 text-[13px] font-medium text-white disabled:opacity-60"
            >
              {addTo.isPending ? "Adicionando…" : "Confirmar"}
            </button>
            <button
              onClick={() => setMode(null)}
              className="text-[12px] text-muted hover:text-primary"
            >
              Cancelar
            </button>
            <span className="text-[11px] text-muted">
              Ativos já presentes na carteira somam +1 cota (preço médio recalculado); os demais
              entram com 1 cota.
            </span>
            {addTo.isError && (
              <span className="text-[11px] text-neg">
                Falha ao adicionar: {(addTo.error as Error)?.message ?? "erro desconhecido"}
              </span>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
