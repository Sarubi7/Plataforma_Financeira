"use client";

import { clsx } from "clsx";

import { toggleAssetSelection, useAssetSelection } from "@/lib/assetSelection";

/** Marca/desmarca um ativo para entrar numa carteira a ser criada (ver SelectionBar). */
export function FlagButton({
  ticker,
  name,
  price,
  className,
}: {
  ticker: string;
  name: string;
  price: number | null;
  className?: string;
}) {
  const { has } = useAssetSelection();
  const flagged = has(ticker);

  return (
    <button
      onClick={(e) => {
        e.preventDefault();
        e.stopPropagation();
        toggleAssetSelection({ ticker, name, price });
      }}
      title={flagged ? "Remover da seleção para carteira" : "Marcar para adicionar a uma carteira"}
      className={clsx(
        "text-[15px] leading-none transition-colors",
        flagged ? "text-accent" : "text-muted hover:text-accent",
        className,
      )}
    >
      {flagged ? "⚑" : "⚐"}
    </button>
  );
}
