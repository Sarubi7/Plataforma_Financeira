"use client";

import Link from "next/link";
import { useMemo, useState } from "react";

import { clsx } from "clsx";

import { useAssets } from "@/lib/hooks";
import { fmtChangePct, fmtCompact, fmtMetric, fmtPrice } from "@/lib/format";
import type { AssetRow } from "@/lib/types";
import { Card } from "@/components/ui/primitives";
import { ScoreBadge } from "@/components/ui/ScoreBadge";
import { ErrorState, LoadingCard } from "@/components/ui/states";
import { StarButton } from "@/components/watchlist/StarButton";

type Col = {
  key: keyof AssetRow;
  label: string;
  render: (r: AssetRow) => React.ReactNode;
  align?: "right";
  numeric?: boolean;
};

const COLS: Col[] = [
  { key: "ticker", label: "Ticker", render: (r) => <span className="font-medium text-primary">{r.ticker}</span> },
  { key: "name", label: "Empresa", render: (r) => <span className="text-secondary">{r.name}</span> },
  { key: "sector", label: "Setor", render: (r) => <span className="text-muted">{r.sector ?? "—"}</span> },
  { key: "price", label: "Preço", numeric: true, align: "right", render: (r) => fmtPrice(r.price) },
  {
    key: "change_pct",
    label: "Var.",
    numeric: true,
    align: "right",
    render: (r) => (
      <span className={r.change_pct == null ? "text-muted" : r.change_pct >= 0 ? "text-pos" : "text-neg"}>
        {fmtChangePct(r.change_pct)}
      </span>
    ),
  },
  { key: "market_cap", label: "Market Cap", numeric: true, align: "right", render: (r) => (r.market_cap ? `R$ ${fmtCompact(r.market_cap)}` : "—") },
  { key: "pl", label: "P/L", numeric: true, align: "right", render: (r) => fmtMetric(r.pl, "x") },
  { key: "pvp", label: "P/VP", numeric: true, align: "right", render: (r) => fmtMetric(r.pvp, "x") },
  { key: "ev_ebitda", label: "EV/EBITDA", numeric: true, align: "right", render: (r) => fmtMetric(r.ev_ebitda, "x") },
  { key: "dividend_yield", label: "DY", numeric: true, align: "right", render: (r) => fmtMetric(r.dividend_yield, "pct") },
  { key: "roe", label: "ROE", numeric: true, align: "right", render: (r) => fmtMetric(r.roe, "pct") },
  { key: "roic", label: "ROIC", numeric: true, align: "right", render: (r) => fmtMetric(r.roic, "pct") },
  { key: "net_debt_ebitda", label: "DL/EBITDA", numeric: true, align: "right", render: (r) => fmtMetric(r.net_debt_ebitda, "ratio") },
  {
    key: "fundamental_score",
    label: "Score",
    numeric: true,
    align: "right",
    render: (r) => <ScoreBadge score={r.fundamental_score} />,
  },
];

const SECTORS_ALL = "Todos os setores";

export function StockExplorer() {
  const { data, isLoading, isError, error, refetch } = useAssets("?limit=1200");
  const [q, setQ] = useState("");
  const [sector, setSector] = useState(SECTORS_ALL);
  const [type, setType] = useState("STOCK+UNIT");
  const [sort, setSort] = useState<keyof AssetRow>("fundamental_score");
  const [asc, setAsc] = useState(false);

  const sectors = useMemo(() => {
    const s = new Set<string>();
    data?.items.forEach((r) => r.sector && s.add(r.sector));
    return [SECTORS_ALL, ...[...s].sort()];
  }, [data]);

  const rows = useMemo(() => {
    let items = data?.items ?? [];
    if (type === "STOCK+UNIT") items = items.filter((r) => r.type === "STOCK" || r.type === "UNIT");
    else if (type !== "TODOS") items = items.filter((r) => r.type === type);
    if (sector !== SECTORS_ALL) items = items.filter((r) => r.sector === sector);
    if (q.trim()) {
      const n = q.toLowerCase();
      items = items.filter((r) => r.ticker.toLowerCase().includes(n) || r.name.toLowerCase().includes(n));
    }
    const present = items.filter((r) => r[sort] != null);
    const absent = items.filter((r) => r[sort] == null);
    present.sort((a, b) => {
      const av = a[sort] as number | string;
      const bv = b[sort] as number | string;
      const cmp = typeof av === "string" ? av.localeCompare(String(bv)) : av - (bv as number);
      return asc ? cmp : -cmp;
    });
    return [...present, ...absent];
  }, [data, q, sector, type, sort, asc]);

  if (isError)
    return (
      <Card>
        <ErrorState error={error} onRetry={() => refetch()} />
      </Card>
    );

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        <input
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder="Buscar ticker ou empresa…"
          className="w-56 rounded-md border border-border-subtle bg-inset px-3 py-1.5 text-[13px] outline-none placeholder:text-muted"
        />
        <select
          value={sector}
          onChange={(e) => setSector(e.target.value)}
          className="rounded-md border border-border-subtle bg-inset px-2 py-1.5 text-[13px]"
        >
          {sectors.map((s) => (
            <option key={s}>{s}</option>
          ))}
        </select>
        <select
          value={type}
          onChange={(e) => setType(e.target.value)}
          className="rounded-md border border-border-subtle bg-inset px-2 py-1.5 text-[13px]"
        >
          <option value="STOCK+UNIT">Ações e Units</option>
          <option value="FII">FIIs</option>
          <option value="ETF">ETFs</option>
          <option value="BDR">BDRs</option>
          <option value="TODOS">Todos</option>
        </select>
        <span className="text-[12px] text-muted">
          {isLoading ? "carregando…" : `${rows.length} ativos`}
        </span>
      </div>

      <Card className="overflow-x-auto">
        {isLoading ? (
          <LoadingCard rows={8} />
        ) : (
          <table className="w-full min-w-[900px] text-[13px]">
            <thead>
              <tr className="border-b border-border-subtle text-[11px] uppercase text-muted">
                {COLS.map((c) => (
                  <th
                    key={c.key}
                    onClick={() => {
                      if (sort === c.key) setAsc(!asc);
                      else {
                        setSort(c.key);
                        setAsc(false);
                      }
                    }}
                    className={clsx(
                      "cursor-pointer select-none px-3 py-2 font-medium hover:text-secondary",
                      c.align === "right" ? "text-right" : "text-left",
                    )}
                  >
                    {c.label}
                    {sort === c.key && <span className="ml-0.5">{asc ? "▲" : "▼"}</span>}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-border-subtle">
              {rows.map((r) => (
                <tr key={r.ticker} className="hover:bg-surface-2/50">
                  {COLS.map((c) => (
                    <td
                      key={c.key}
                      className={clsx(
                        "px-3 py-2",
                        c.align === "right" && "text-right",
                        c.numeric && "tnum",
                      )}
                    >
                      {c.key === "ticker" ? (
                        <span className="flex items-center gap-1.5">
                          <StarButton ticker={r.ticker} />
                          <Link href={`/empresas/${r.ticker}`} className="hover:underline">
                            {c.render(r)}
                          </Link>
                        </span>
                      ) : (
                        c.render(r)
                      )}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
      <p className="text-[10px] text-muted">
        Fundamentos: cálculo próprio a partir da CVM (Camada 1) ou Fundamentus. Preços: Yahoo
        Finance. &quot;—&quot; = dado não disponível.
      </p>
    </div>
  );
}
