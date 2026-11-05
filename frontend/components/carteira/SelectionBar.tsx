"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { clearAssetSelection, removeFromAssetSelection, useAssetSelection } from "@/lib/assetSelection";
import { useCreatePortfolioFromSelection } from "@/lib/hooks";

/** Barra flutuante com os ativos marcados (⚐) nas telas de Consenso/Oportunidades,
 * para criar de uma vez uma carteira com todos eles. Fica visível em qualquer página
 * que a renderize enquanto houver ao menos um ativo marcado (seleção é global). */
export function SelectionBar() {
  const { items, count } = useAssetSelection();
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [name, setName] = useState("");
  const create = useCreatePortfolioFromSelection();

  if (count === 0) return null;

  async function submit() {
    if (!name.trim()) return;
    const p = await create.mutateAsync({ name: name.trim(), items });
    clearAssetSelection();
    setOpen(false);
    setName("");
    router.push(`/carteira/${p.id}`);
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
          {!open && (
            <button
              onClick={() => setOpen(true)}
              className="shrink-0 rounded-md bg-accent px-3 py-1.5 text-[13px] font-medium text-white"
            >
              Criar carteira com selecionados
            </button>
          )}
        </div>

        {open && (
          <div className="flex flex-wrap items-center gap-2 border-t border-border-subtle pt-2">
            <input
              autoFocus
              value={name}
              onChange={(e) => setName(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && submit()}
              placeholder="Nome da nova carteira"
              className="w-56 rounded-md border border-border-subtle bg-inset px-3 py-1.5 text-[13px]"
            />
            <button
              onClick={submit}
              disabled={create.isPending || !name.trim()}
              className="rounded-md bg-accent px-3 py-1.5 text-[13px] font-medium text-white disabled:opacity-60"
            >
              {create.isPending ? "Criando…" : "Confirmar"}
            </button>
            <button
              onClick={() => setOpen(false)}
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
      </div>
    </div>
  );
}
