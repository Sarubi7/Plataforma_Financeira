"use client";

import Link from "next/link";
import { useState } from "react";

import { clsx } from "clsx";

import { useWatchlist, useWatchlistMutations, useWatchlists } from "@/lib/hooks";
import { fmtMetric, fmtPrice } from "@/lib/format";
import { Card, Delta } from "@/components/ui/primitives";
import { ScoreBadge } from "@/components/ui/ScoreBadge";
import { EmptyState, LoadingCard } from "@/components/ui/states";

function ItemsTable({ id }: { id: number }) {
  const { data, isLoading } = useWatchlist(id);
  const { removeItem } = useWatchlistMutations();

  if (isLoading) return <LoadingCard rows={4} />;
  if (!data) return null;

  return (
    <Card className="overflow-x-auto">
      {data.items.length === 0 ? (
        <p className="p-6 text-center text-[13px] text-muted">
          Lista vazia. Use a estrela (☆) nas páginas de Empresas para adicionar ativos.
        </p>
      ) : (
        <table className="w-full min-w-[840px] text-[13px]">
          <thead>
            <tr className="border-b border-border-subtle text-[11px] uppercase text-muted">
              <th className="px-4 py-2 text-left font-medium">Ativo</th>
              <th className="px-4 py-2 text-right font-medium">Preço</th>
              <th className="px-4 py-2 text-right font-medium">Dia</th>
              <th className="px-4 py-2 text-right font-medium">Semana</th>
              <th className="px-4 py-2 text-right font-medium">Mês</th>
              <th className="px-4 py-2 text-right font-medium">P/L</th>
              <th className="px-4 py-2 text-right font-medium">DY</th>
              <th className="px-4 py-2 text-right font-medium">Score</th>
              <th className="px-4 py-2" />
            </tr>
          </thead>
          <tbody className="divide-y divide-border-subtle">
            {data.items.map((it) => (
              <tr key={it.ticker} className="hover:bg-surface-2/40">
                <td className="px-4 py-2">
                  <Link href={`/empresas/${it.ticker}`} className="font-medium text-primary hover:underline">
                    {it.ticker}
                  </Link>
                  <span className="block text-[10px] text-muted">{it.note || it.sector || ""}</span>
                </td>
                <td className="tnum px-4 py-2 text-right">{fmtPrice(it.price)}</td>
                <td className="tnum px-4 py-2 text-right">
                  <Delta value={it.change_day_pct} className="text-[12px]" />
                </td>
                <td className="tnum px-4 py-2 text-right">
                  <Delta value={it.change_week_pct} className="text-[12px]" />
                </td>
                <td className="tnum px-4 py-2 text-right">
                  <Delta value={it.change_month_pct} className="text-[12px]" />
                </td>
                <td className="tnum px-4 py-2 text-right">{fmtMetric(it.pl, "x")}</td>
                <td className="tnum px-4 py-2 text-right">{fmtMetric(it.dividend_yield, "pct")}</td>
                <td className="px-4 py-2 text-right">
                  <ScoreBadge score={it.fundamental_score} />
                </td>
                <td className="px-3 py-2 text-right">
                  <button
                    onClick={() => removeItem.mutate({ id, ticker: it.ticker })}
                    className="text-[11px] text-muted hover:text-neg"
                  >
                    remover
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </Card>
  );
}

export default function WatchlistPage() {
  const { data: lists, isLoading } = useWatchlists();
  const { create, remove } = useWatchlistMutations();
  const [name, setName] = useState("");
  const [active, setActive] = useState<number | null>(null);

  const current = active ?? lists?.[0]?.id ?? null;

  return (
    <div className="space-y-5">
      <header>
        <h1 className="text-xl font-semibold tracking-tight">Watchlist</h1>
        <p className="text-[13px] text-muted">
          Listas temáticas de ativos para acompanhar — variação, valuation e score.
        </p>
      </header>

      <Card className="flex flex-wrap items-end gap-3 p-4">
        <input
          value={name}
          onChange={(e) => setName(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && name.trim()) {
              create.mutate(name.trim());
              setName("");
            }
          }}
          placeholder="Nova lista (ex.: Dividendos, Estudar…)"
          className="w-64 rounded-md border border-border-subtle bg-inset px-3 py-1.5 text-[13px]"
        />
        <button
          onClick={() => {
            if (name.trim()) {
              create.mutate(name.trim());
              setName("");
            }
          }}
          className="rounded-md bg-accent px-3 py-1.5 text-[13px] font-medium text-white"
        >
          Criar
        </button>
      </Card>

      {isLoading ? (
        <LoadingCard rows={3} />
      ) : !lists || lists.length === 0 ? (
        <Card>
          <EmptyState message="Nenhuma watchlist ainda. Crie a primeira acima." />
        </Card>
      ) : (
        <>
          <div className="flex flex-wrap gap-2">
            {lists.map((l) => (
              <button
                key={l.id}
                onClick={() => setActive(l.id)}
                className={clsx(
                  "flex items-center gap-2 rounded-md border px-3 py-1.5 text-[13px]",
                  current === l.id
                    ? "border-accent bg-accent-weak/40 text-primary"
                    : "border-border-subtle text-secondary hover:border-border-strong",
                )}
              >
                {l.name}
                <span className="text-[11px] text-muted">{l.n_items}</span>
                {current === l.id && (
                  <span
                    onClick={(e) => {
                      e.stopPropagation();
                      if (confirm(`Excluir a lista "${l.name}"?`)) remove.mutate(l.id);
                    }}
                    className="text-muted hover:text-neg"
                  >
                    ×
                  </span>
                )}
              </button>
            ))}
          </div>
          {current != null && <ItemsTable id={current} />}
        </>
      )}
    </div>
  );
}
