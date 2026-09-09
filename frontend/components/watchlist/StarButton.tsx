"use client";

import { useState } from "react";

import { clsx } from "clsx";

import { useWatchlistMutations, useWatchlists } from "@/lib/hooks";

/** Botão ⭐ para adicionar um ticker a uma watchlist (cria uma se não houver). */
export function StarButton({ ticker, className }: { ticker: string; className?: string }) {
  const { data: lists } = useWatchlists();
  const { add, create } = useWatchlistMutations();
  const [open, setOpen] = useState(false);
  const [newName, setNewName] = useState("");

  const inSome = false; // (sem consultar item a item; feedback pós-clique via toast simples)

  async function addTo(id: number) {
    add.mutate({ id, ticker });
    setOpen(false);
  }

  async function createAndAdd() {
    if (!newName.trim()) return;
    const wl = await create.mutateAsync(newName.trim());
    add.mutate({ id: wl.id, ticker });
    setNewName("");
    setOpen(false);
  }

  return (
    <div className={clsx("relative inline-block", className)}>
      <button
        onClick={() => setOpen((o) => !o)}
        title="Adicionar à watchlist"
        className={clsx(
          "text-[15px] leading-none transition-colors",
          inSome ? "text-warn" : "text-muted hover:text-warn",
        )}
      >
        {add.isSuccess ? "★" : "☆"}
      </button>

      {open && (
        <>
          <div className="fixed inset-0 z-40" onClick={() => setOpen(false)} />
          <div className="absolute right-0 z-50 mt-1 w-52 rounded-md border border-border-strong bg-surface p-2 text-[13px] shadow-xl">
            <p className="px-1 pb-1 text-[10px] uppercase text-muted">Adicionar {ticker} a…</p>
            {(lists ?? []).map((l) => (
              <button
                key={l.id}
                onClick={() => addTo(l.id)}
                className="block w-full rounded px-2 py-1 text-left hover:bg-surface-2"
              >
                {l.name} <span className="text-muted">({l.n_items})</span>
              </button>
            ))}
            <div className="mt-1 flex gap-1 border-t border-border-subtle pt-1.5">
              <input
                value={newName}
                onChange={(e) => setNewName(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && createAndAdd()}
                placeholder="nova lista"
                className="w-full rounded border border-border-subtle bg-inset px-2 py-1 text-[12px]"
              />
              <button onClick={createAndAdd} className="rounded bg-accent px-2 text-[12px] text-white">
                +
              </button>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
