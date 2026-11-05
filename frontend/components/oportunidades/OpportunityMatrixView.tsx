"use client";

import Link from "next/link";
import { useMemo, useState } from "react";

import { clsx } from "clsx";

import { useAssets, useOpportunityMatrix } from "@/lib/hooks";
import { fmtNumber, fmtPrice } from "@/lib/format";
import { Card } from "@/components/ui/primitives";
import { EmptyState, ErrorState, LoadingCard } from "@/components/ui/states";
import { SortableHeader, type SortOrder } from "@/components/ui/SortableHeader";
import { FlagButton } from "@/components/carteira/FlagButton";
import { SelectionBar } from "@/components/carteira/SelectionBar";
import type { OpportunityRow, PortfolioHoldingRef } from "@/lib/types";

const pct = (v: number | null | undefined, d = 1) => (v == null ? "—" : `${fmtNumber(v, d)}%`);

const CLASSIFICATIONS = ["", "Oportunidade", "Monitorar", "Avaliar preço", "Sem sinal"];
const SECTORS_ALL = "";

function classificationTone(c: string): string {
  if (c === "Oportunidade") return "bg-[var(--pos-bg)] text-pos";
  if (c === "Monitorar") return "bg-[var(--warn-bg)] text-warn";
  if (c === "Avaliar preço") return "bg-[var(--neg-bg)] text-neg";
  return "bg-surface-2 text-muted";
}

const KIND_LABEL: Record<string, string> = {
  minha_carteira: "minha",
  modelo: "modelo",
  consultor: "consultor",
};

function HoldingBadges({ holdings }: { holdings: PortfolioHoldingRef[] }) {
  if (holdings.length === 0) return <span className="text-muted">—</span>;
  return (
    <div className="flex flex-wrap gap-1">
      {holdings.map((h) => (
        <span
          key={h.portfolio_id}
          title={`${h.portfolio_name} — ${fmtNumber(h.weight_pct, 1)}%`}
          className="rounded bg-surface-2 px-1.5 py-0.5 text-[10px] text-secondary"
        >
          {KIND_LABEL[h.kind] ?? h.kind}
        </span>
      ))}
    </div>
  );
}

function Row({ r }: { r: OpportunityRow }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <tr
        className="cursor-pointer border-b border-border-subtle/60 hover:bg-surface-2/40"
        onClick={() => setOpen((v) => !v)}
      >
        <td className="px-2 py-2 text-center">
          <FlagButton ticker={r.ticker} name={r.name} price={r.price} />
        </td>
        <td className="px-3 py-2">
          <Link
            href={`/empresas/${r.ticker}`}
            className="font-medium text-primary hover:underline"
            onClick={(e) => e.stopPropagation()}
          >
            {r.ticker}
          </Link>
          <p className="max-w-[160px] truncate text-[11px] text-muted">{r.name}</p>
        </td>
        <td className="px-3 py-2 text-secondary">{r.sector ?? "—"}</td>
        <td className="tnum px-3 py-2 text-right text-secondary">{fmtPrice(r.price)}</td>
        <td className="tnum px-3 py-2 text-right text-secondary">{pct(r.margin_of_safety_pct)}</td>
        <td className="tnum px-3 py-2 text-right text-secondary">{pct(r.discount_vs_median_pct)}</td>
        <td className="tnum px-3 py-2 text-right text-secondary">
          {r.fundamental_score != null ? fmtNumber(r.fundamental_score, 0) : "—"}
        </td>
        <td className="px-3 py-2">
          <HoldingBadges holdings={r.holdings} />
        </td>
        <td className="px-3 py-2">
          <span className={clsx("rounded px-1.5 py-0.5 text-[11px] font-medium", classificationTone(r.classification))}>
            {r.classification}
          </span>
        </td>
      </tr>
      {open && r.classification_reasons.length > 0 && (
        <tr className="border-b border-border-subtle/60 bg-surface-2/20">
          <td colSpan={9} className="px-3 py-2 text-[11px] text-muted">
            {r.classification_reasons.join(" · ")}
          </td>
        </tr>
      )}
    </>
  );
}

export function OpportunityMatrixView() {
  const [classification, setClassification] = useState("");
  const [sort, setSort] = useState("discount");
  const [order, setOrder] = useState<SortOrder>("desc");
  const [minPortfolios, setMinPortfolios] = useState(0);
  const [onlyOwn, setOnlyOwn] = useState(false);
  const [sector, setSector] = useState(SECTORS_ALL);
  const [search, setSearch] = useState("");

  function onSort(field: string) {
    if (field === sort) setOrder((o) => (o === "desc" ? "asc" : "desc"));
    else {
      setSort(field);
      setOrder("desc");
    }
  }

  const assets = useAssets("?limit=1200");
  const sectors = useMemo(() => {
    const s = new Set<string>();
    assets.data?.items.forEach((r) => r.sector && s.add(r.sector));
    return [SECTORS_ALL, ...[...s].sort()];
  }, [assets.data]);

  const { data, isLoading, isError, error, refetch } = useOpportunityMatrix({
    classification: classification || undefined,
    sort,
    order,
    min_portfolios: minPortfolios || undefined,
    only_own: onlyOwn || undefined,
    sector: sector || undefined,
    search: search.trim() || undefined,
    limit: 80,
  });

  return (
    <div className="space-y-4">
      <div className="rounded-[var(--radius-card)] border border-[var(--warn-bg)] bg-[var(--warn-bg)] px-4 py-2.5 text-[12px] leading-relaxed text-warn">
        <strong>Combinação de sinais, não recomendação.</strong> Cruza valor justo, consenso de
        analistas, presença nas carteiras monitoradas (sua, a Quantitativa Ótima e as importadas de
        consultores) e Fundamental Score — a classificação é uma regra de corte transparente, não
        um modelo preditivo. Clique numa linha para ver o porquê da classificação.
      </div>

      <Card className="flex flex-wrap items-end gap-3 p-4">
        <label className="flex flex-col gap-1">
          <span className="text-[10px] uppercase text-muted">Ticker ou empresa</span>
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Ex.: BBAS3"
            className="w-40 rounded-md border border-border-subtle bg-inset px-3 py-1.5 text-[13px] outline-none placeholder:text-muted"
          />
        </label>
        <label className="flex flex-col gap-1">
          <span className="text-[10px] uppercase text-muted">Setor</span>
          <select
            value={sector}
            onChange={(e) => setSector(e.target.value)}
            className="max-w-[200px] rounded-md border border-border-subtle bg-inset px-2 py-1.5 text-[13px]"
          >
            {sectors.map((s) => (
              <option key={s} value={s}>
                {s || "qualquer"}
              </option>
            ))}
          </select>
        </label>
        <label className="flex flex-col gap-1">
          <span className="text-[10px] uppercase text-muted">Classificação</span>
          <select
            value={classification}
            onChange={(e) => setClassification(e.target.value)}
            className="rounded-md border border-border-subtle bg-inset px-3 py-1.5 text-[13px]"
          >
            {CLASSIFICATIONS.map((c) => (
              <option key={c} value={c}>
                {c || "qualquer"}
              </option>
            ))}
          </select>
        </label>
        <label className="flex flex-col gap-1">
          <span className="text-[10px] uppercase text-muted">Mín. carteiras</span>
          <input
            type="number"
            min={0}
            value={minPortfolios}
            onChange={(e) => setMinPortfolios(Number(e.target.value))}
            className="w-20 rounded-md border border-border-subtle bg-inset px-3 py-1.5 text-[13px]"
          />
        </label>
        <label className="flex items-center gap-2 pb-1.5 text-[13px] text-secondary">
          <input type="checkbox" checked={onlyOwn} onChange={(e) => setOnlyOwn(e.target.checked)} />
          só na minha carteira
        </label>
      </Card>

      {isLoading ? (
        <LoadingCard rows={6} />
      ) : isError ? (
        <Card>
          <ErrorState error={error} onRetry={() => refetch()} />
        </Card>
      ) : !data || data.items.length === 0 ? (
        <Card>
          <EmptyState message="Nenhum ativo encontrado com esses filtros." />
        </Card>
      ) : (
        <Card className="overflow-x-auto p-0">
          <table className="w-full text-[13px]">
            <thead className="text-[11px] uppercase tracking-wide text-muted">
              <tr className="border-b border-border-subtle">
                <th className="px-2 py-2" title="Marcar para criar carteira" />
                <th className="px-3 py-2 text-left font-medium">Ativo</th>
                <th className="px-3 py-2 text-left font-medium">Setor</th>
                <SortableHeader label="Preço" field="price" sort={sort} order={order} onSort={onSort} align="right" />
                <SortableHeader label="Desc. valor justo" field="margin_of_safety_pct" sort={sort} order={order} onSort={onSort} align="right" />
                <SortableHeader label="Desc. consenso" field="discount_vs_median_pct" sort={sort} order={order} onSort={onSort} align="right" />
                <SortableHeader label="Score" field="fundamental_score" sort={sort} order={order} onSort={onSort} align="right" />
                <SortableHeader label="Carteiras" field="n_portfolios" sort={sort} order={order} onSort={onSort} />
                <th className="px-3 py-2 text-left font-medium">Classificação</th>
              </tr>
            </thead>
            <tbody>
              {data.items.map((r) => (
                <Row key={r.ticker} r={r} />
              ))}
            </tbody>
          </table>
          <p className="px-3 py-2 text-[10px] text-muted">
            {data.total} ativo(s) no total · {data.note}
          </p>
        </Card>
      )}
      <SelectionBar />
    </div>
  );
}
