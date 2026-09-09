"use client";

import { useMemo, useState } from "react";

import { useAssets, usePositionMutation } from "@/lib/hooks";
import { ApiError } from "@/lib/api";
import type { Position } from "@/lib/types";

export function PositionForm({
  portfolioId,
  editing,
  onDone,
}: {
  portfolioId: number;
  editing?: Position | null;
  onDone: () => void;
}) {
  const { data: universe } = useAssets("?limit=500");
  const { upsert } = usePositionMutation(portfolioId);
  const [ticker, setTicker] = useState(editing?.ticker ?? "");
  const [qty, setQty] = useState(editing ? String(editing.quantity) : "");
  const [avg, setAvg] = useState(editing?.avg_price != null ? String(editing.avg_price) : "");

  const options = useMemo(
    () => (universe?.items ?? []).map((r) => r.ticker).sort(),
    [universe],
  );

  const err = upsert.error;
  const msg = err instanceof ApiError ? err.message : err ? "Erro ao salvar." : null;

  function submit(e: React.FormEvent) {
    e.preventDefault();
    const q = Number(qty);
    if (!ticker || !q || q <= 0) return;
    upsert.mutate(
      { ticker, quantity: q, avg_price: avg ? Number(avg) : null },
      { onSuccess: onDone },
    );
  }

  return (
    <form onSubmit={submit} className="flex flex-wrap items-end gap-3 rounded-md border border-border-subtle bg-surface-2/40 p-3">
      <label className="flex flex-col gap-1">
        <span className="text-[10px] uppercase text-muted">Ativo</span>
        <input
          list="tickers"
          value={ticker}
          disabled={!!editing}
          onChange={(e) => setTicker(e.target.value.toUpperCase())}
          className="w-28 rounded border border-border-subtle bg-inset px-2 py-1.5 text-[13px] disabled:opacity-60"
          placeholder="PETR4"
        />
        <datalist id="tickers">
          {options.map((t) => (
            <option key={t} value={t} />
          ))}
        </datalist>
      </label>
      <label className="flex flex-col gap-1">
        <span className="text-[10px] uppercase text-muted">Quantidade</span>
        <input
          value={qty}
          onChange={(e) => setQty(e.target.value)}
          inputMode="decimal"
          className="tnum w-24 rounded border border-border-subtle bg-inset px-2 py-1.5 text-[13px]"
        />
      </label>
      <label className="flex flex-col gap-1">
        <span className="text-[10px] uppercase text-muted">Preço médio (opcional)</span>
        <input
          value={avg}
          onChange={(e) => setAvg(e.target.value)}
          inputMode="decimal"
          className="tnum w-28 rounded border border-border-subtle bg-inset px-2 py-1.5 text-[13px]"
        />
      </label>
      <button
        type="submit"
        disabled={upsert.isPending}
        className="rounded-md bg-accent px-3 py-1.5 text-[13px] font-medium text-white disabled:opacity-60"
      >
        {editing ? "Salvar" : "Adicionar"}
      </button>
      <button type="button" onClick={onDone} className="text-[12px] text-muted hover:text-secondary">
        cancelar
      </button>
      {msg && <span className="text-[12px] text-neg">{msg}</span>}
    </form>
  );
}
