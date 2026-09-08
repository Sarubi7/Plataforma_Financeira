"use client";

import { useRouter } from "next/navigation";
import { useEffect, useMemo, useRef, useState } from "react";

import { useQuery } from "@tanstack/react-query";
import { clsx } from "clsx";

import { api } from "@/lib/api";

export function GlobalSearch() {
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [q, setQ] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setOpen(true);
      }
      if (e.key === "Escape") setOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  useEffect(() => {
    if (open) inputRef.current?.focus();
  }, [open]);

  const { data } = useQuery({
    queryKey: ["asset-search"],
    queryFn: () => api.assets("?limit=500"),
    staleTime: 5 * 60_000,
    enabled: open,
  });

  const results = useMemo(() => {
    if (!data) return [];
    const needle = q.trim().toLowerCase();
    if (!needle) return data.items.slice(0, 8);
    return data.items
      .filter(
        (a) =>
          a.ticker.toLowerCase().includes(needle) || a.name.toLowerCase().includes(needle),
      )
      .slice(0, 8);
  }, [data, q]);

  function go(ticker: string) {
    setOpen(false);
    setQ("");
    router.push(`/empresas/${ticker}`);
  }

  return (
    <>
      <button
        onClick={() => setOpen(true)}
        className="flex w-full max-w-sm items-center gap-2 rounded-md border border-border-subtle bg-inset px-3 py-1.5 text-[13px] text-muted hover:border-border-strong"
      >
        <span>⌕</span>
        <span className="flex-1 text-left">Buscar ticker ou empresa…</span>
        <kbd className="rounded border border-border-subtle px-1 text-[10px]">Ctrl K</kbd>
      </button>

      {open && (
        <div
          className="fixed inset-0 z-50 flex items-start justify-center bg-black/50 pt-[15vh]"
          onClick={() => setOpen(false)}
        >
          <div
            className="w-full max-w-lg overflow-hidden rounded-lg border border-border-strong bg-surface shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <input
              ref={inputRef}
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder="PETR4, Vale, WEG…"
              className="w-full bg-transparent px-4 py-3 text-sm outline-none placeholder:text-muted"
            />
            <div className="max-h-80 overflow-y-auto border-t border-border-subtle">
              {results.length === 0 && (
                <p className="px-4 py-6 text-center text-[13px] text-muted">
                  Nenhum ativo encontrado.
                </p>
              )}
              {results.map((a) => (
                <button
                  key={a.ticker}
                  onClick={() => go(a.ticker)}
                  className={clsx(
                    "flex w-full items-center justify-between px-4 py-2 text-left text-[13px]",
                    "hover:bg-surface-2",
                  )}
                >
                  <span className="tnum font-medium text-primary">{a.ticker}</span>
                  <span className="flex-1 truncate px-3 text-secondary">{a.name}</span>
                  <span className="text-muted">{a.sector ?? "—"}</span>
                </button>
              ))}
            </div>
            <p className="border-t border-border-subtle px-4 py-2 text-[10px] text-muted">
              A página da empresa chega na Fase 2. Por ora, a busca localiza o ativo no universo.
            </p>
          </div>
        </div>
      )}
    </>
  );
}
