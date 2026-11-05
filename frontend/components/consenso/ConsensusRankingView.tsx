"use client";

import Link from "next/link";
import { useMemo, useState } from "react";

import { clsx } from "clsx";

import { useAssets, useConsensusRanking, useConsensusSummary } from "@/lib/hooks";
import { fmtNumber, fmtPrice } from "@/lib/format";
import { Card } from "@/components/ui/primitives";
import { EmptyState, ErrorState, LoadingCard } from "@/components/ui/states";
import { SortableHeader, type SortOrder } from "@/components/ui/SortableHeader";
import { FlagButton } from "@/components/carteira/FlagButton";
import { SelectionBar } from "@/components/carteira/SelectionBar";

const pct = (v: number | null | undefined, d = 1) => (v == null ? "—" : `${fmtNumber(v, d)}%`);

const RELIABILITIES = ["", "alta", "moderada", "baixa", "insuficiente"];
const SECTORS_ALL = "";

function discountTone(band: string | null): string {
  if (band === "Desconto extremo" || band === "Desconto relevante") return "text-pos";
  if (band === "Desconto moderado") return "text-warn";
  if (band === "Próximo do preço justo") return "text-secondary";
  return "text-neg";
}

function reliabilityBadge(r: string) {
  const cls =
    r === "alta"
      ? "bg-[var(--pos-bg)] text-pos"
      : r === "moderada"
        ? "bg-[var(--warn-bg)] text-warn"
        : r === "baixa"
          ? "bg-[var(--neg-bg)] text-neg"
          : "bg-surface-2 text-muted";
  return <span className={clsx("rounded px-1.5 py-0.5 text-[10px] uppercase", cls)}>{r}</span>;
}

export function ConsensusRankingView() {
  const [sort, setSort] = useState("discount_vs_mean_pct");
  const [order, setOrder] = useState<SortOrder>("desc");
  const [minAnalysts, setMinAnalysts] = useState(0);
  const [minReliability, setMinReliability] = useState("");
  const [minMarketCap, setMinMarketCap] = useState(0);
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

  const summary = useConsensusSummary();
  const ranking = useConsensusRanking({
    sort,
    order,
    min_analysts: minAnalysts || undefined,
    min_reliability: minReliability || undefined,
    min_market_cap: minMarketCap || undefined,
    sector: sector || undefined,
    search: search.trim() || undefined,
    limit: 50,
  });

  return (
    <div className="space-y-4">
      <div className="rounded-[var(--radius-card)] border border-[var(--warn-bg)] bg-[var(--warn-bg)] px-4 py-2.5 text-[12px] leading-relaxed text-warn">
        <strong>Consenso de analistas, não recomendação.</strong> Preço-alvo e distribuição de
        recomendações vêm agregados do Yahoo Finance (fonte não-oficial) — não há, nesta fonte, os
        valores individuais de cada analista nem a instituição responsável. Desconto alto com poucos
        analistas (confiabilidade baixa/insuficiente) é sinal de ruído, não de oportunidade.
      </div>

      {summary.data && (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
          <SummaryCard label="Ativos cobertos" value={String(summary.data.n_assets)} />
          <SummaryCard label="Desconto > 20%" value={String(summary.data.n_discount_above_20)} />
          <SummaryCard label="Desconto > 40%" value={String(summary.data.n_discount_above_40)} />
          <SummaryCard label="Potencial médio" value={pct(summary.data.avg_potential_pct)} />
          <SummaryCard label="Consenso positivo" value={String(summary.data.n_positive_consensus)} />
          <SummaryCard label="Alta confiabilidade" value={String(summary.data.n_high_reliability)} />
        </div>
      )}

      <Card className="flex flex-wrap items-end gap-3 p-4">
        <label className="flex flex-col gap-1">
          <span className="text-[10px] uppercase text-muted">Ticker ou empresa</span>
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Ex.: BBDC4"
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
          <span className="text-[10px] uppercase text-muted">Mín. analistas</span>
          <input
            type="number"
            min={0}
            value={minAnalysts}
            onChange={(e) => setMinAnalysts(Number(e.target.value))}
            className="w-24 rounded-md border border-border-subtle bg-inset px-3 py-1.5 text-[13px]"
          />
        </label>
        <label className="flex flex-col gap-1">
          <span className="text-[10px] uppercase text-muted">Confiabilidade mínima</span>
          <select
            value={minReliability}
            onChange={(e) => setMinReliability(e.target.value)}
            className="rounded-md border border-border-subtle bg-inset px-3 py-1.5 text-[13px]"
          >
            {RELIABILITIES.map((r) => (
              <option key={r} value={r}>
                {r || "qualquer"}
              </option>
            ))}
          </select>
        </label>
        <label className="flex flex-col gap-1">
          <span className="text-[10px] uppercase text-muted">Market cap mín. (R$ mi)</span>
          <input
            type="number"
            min={0}
            step={100}
            value={minMarketCap / 1e6}
            onChange={(e) => setMinMarketCap(Number(e.target.value) * 1e6)}
            className="w-28 rounded-md border border-border-subtle bg-inset px-3 py-1.5 text-[13px]"
          />
        </label>
      </Card>

      {ranking.isLoading ? (
        <LoadingCard rows={6} />
      ) : ranking.isError ? (
        <Card>
          <ErrorState error={ranking.error} onRetry={() => ranking.refetch()} />
        </Card>
      ) : !ranking.data || ranking.data.items.length === 0 ? (
        <Card>
          <EmptyState message="Nenhum ativo encontrado com esses filtros — tente afrouxá-los, ou rode 'refresh-consensus' se o ranking ainda estiver vazio." />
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
                <SortableHeader label="Alvo médio" field="target_mean" sort={sort} order={order} onSort={onSort} align="right" />
                <SortableHeader label="Desc. médio" field="discount_vs_mean_pct" sort={sort} order={order} onSort={onSort} align="right" />
                <SortableHeader label="Desc. mediano" field="discount_vs_median_pct" sort={sort} order={order} onSort={onSort} align="right" />
                <th className="px-3 py-2 text-left font-medium">Consenso</th>
                <SortableHeader label="Analistas" field="n_analysts" sort={sort} order={order} onSort={onSort} align="right" />
                <th className="px-3 py-2 text-left font-medium">Confiabilidade</th>
                <SortableHeader label="Score" field="fundamental_score" sort={sort} order={order} onSort={onSort} align="right" />
              </tr>
            </thead>
            <tbody>
              {ranking.data.items.map((i) => (
                <tr key={i.ticker} className="border-b border-border-subtle/60 hover:bg-surface-2/40">
                  <td className="px-2 py-2 text-center">
                    <FlagButton ticker={i.ticker} name={i.name} price={i.price} />
                  </td>
                  <td className="px-3 py-2">
                    <Link href={`/empresas/${i.ticker}`} className="font-medium text-primary hover:underline">
                      {i.ticker}
                    </Link>
                    <p className="max-w-[160px] truncate text-[11px] text-muted">{i.name}</p>
                  </td>
                  <td className="px-3 py-2 text-secondary">{i.sector ?? "—"}</td>
                  <td className="tnum px-3 py-2 text-right text-secondary">{fmtPrice(i.price)}</td>
                  <td className="tnum px-3 py-2 text-right text-secondary">{fmtPrice(i.target_mean)}</td>
                  <td className={clsx("tnum px-3 py-2 text-right font-medium", discountTone(i.discount_band))}>
                    {pct(i.discount_vs_mean_pct)}
                    <p className="text-[10px] font-normal text-muted">{i.discount_band}</p>
                  </td>
                  <td className="tnum px-3 py-2 text-right text-secondary">{pct(i.discount_vs_median_pct)}</td>
                  <td className="px-3 py-2 text-secondary">{i.recommendation_label ?? "—"}</td>
                  <td className="tnum px-3 py-2 text-right text-secondary">{i.n_analysts ?? "—"}</td>
                  <td className="px-3 py-2">{reliabilityBadge(i.reliability)}</td>
                  <td className="tnum px-3 py-2 text-right text-secondary">
                    {i.fundamental_score != null ? fmtNumber(i.fundamental_score, 0) : "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="px-3 py-2 text-[10px] text-muted">{ranking.data.note}</p>
        </Card>
      )}
      <SelectionBar />
    </div>
  );
}

function SummaryCard({ label, value }: { label: string; value: string }) {
  return (
    <Card className="p-3">
      <p className="text-[10px] uppercase tracking-wider text-muted">{label}</p>
      <p className="tnum mt-1 text-lg font-semibold text-primary">{value}</p>
    </Card>
  );
}
