"use client";

import { clsx } from "clsx";

import { useCompanyConsensus } from "@/lib/hooks";
import { fmtNumber, fmtPrice } from "@/lib/format";
import { Card } from "@/components/ui/primitives";
import { LoadingCard } from "@/components/ui/states";
import type { ConsensusResponse, RecommendationCounts } from "@/lib/types";

const pct = (v: number | null | undefined, d = 1) => (v == null ? "—" : `${fmtNumber(v, d)}%`);

function discountTone(band: string | null): "pos" | "warn" | "neg" | "neutral" {
  if (!band) return "neutral";
  if (band === "Desconto extremo" || band === "Desconto relevante") return "pos";
  if (band === "Desconto moderado") return "warn";
  if (band === "Próximo do preço justo") return "neutral";
  return "neg";
}

function reliabilityTone(r: string): "pos" | "warn" | "neg" | "neutral" {
  if (r === "alta") return "pos";
  if (r === "moderada") return "warn";
  if (r === "baixa") return "neg";
  return "neutral";
}

const TONE_CLASS: Record<string, string> = {
  pos: "bg-[var(--pos-bg)] text-pos",
  warn: "bg-[var(--warn-bg)] text-warn",
  neg: "bg-[var(--neg-bg)] text-neg",
  neutral: "bg-surface-2 text-secondary",
};

function DistributionBar({ d }: { d: RecommendationCounts }) {
  const segs: [string, number, string][] = [
    ["Compra forte", d.distribution_pct.strong_buy ?? 0, "#16a34a"],
    ["Compra", d.distribution_pct.buy ?? 0, "#4ade80"],
    ["Neutro", d.distribution_pct.hold ?? 0, "#94a3b8"],
    ["Venda", d.distribution_pct.sell ?? 0, "#f87171"],
    ["Venda forte", d.distribution_pct.strong_sell ?? 0, "#dc2626"],
  ];
  return (
    <div>
      <div className="flex h-3 overflow-hidden rounded">
        {segs.map(([label, v, color]) => (
          <div key={label} style={{ width: `${v}%`, background: color }} title={`${label}: ${v}%`} />
        ))}
      </div>
      <div className="mt-2 flex flex-wrap gap-x-3 gap-y-1 text-[10px] text-muted">
        {segs.map(([label, v, color]) => (
          <span key={label} className="flex items-center gap-1">
            <span className="h-1.5 w-1.5 rounded-full" style={{ background: color }} />
            {label} {fmtNumber(v, 0)}%
          </span>
        ))}
      </div>
    </div>
  );
}

/** As 3 métricas-resumo (preço-alvo médio, desconto, consenso). */
export function ConsensusSummaryCards({ data }: { data: ConsensusResponse }) {
  return (
    <div className="grid gap-3 sm:grid-cols-3">
      <Card className="p-4">
        <p className="text-[10px] uppercase tracking-wider text-muted">Preço-alvo médio</p>
        <p className="tnum mt-1 text-xl font-semibold text-primary">{fmtPrice(data.target_mean)}</p>
        <p className="mt-0.5 text-[11px] text-muted">
          mediana {fmtPrice(data.target_median)} · mín {fmtPrice(data.target_low)} · máx{" "}
          {fmtPrice(data.target_high)}
        </p>
      </Card>
      <Card className="p-4">
        <p className="text-[10px] uppercase tracking-wider text-muted">Desconto sobre o alvo médio</p>
        <p
          className={clsx(
            "tnum mt-1 inline-block rounded px-2 py-0.5 text-xl font-semibold",
            TONE_CLASS[discountTone(data.discount_band)],
          )}
        >
          {pct(data.discount_vs_mean_pct)}
        </p>
        <p className="mt-0.5 text-[11px] text-muted">{data.discount_band ?? "—"}</p>
      </Card>
      <Card className="p-4">
        <p className="text-[10px] uppercase tracking-wider text-muted">Consenso dos analistas</p>
        <p className="tnum mt-1 text-xl font-semibold text-primary">{data.recommendation_label ?? "—"}</p>
        <p className="mt-0.5 text-[11px] text-muted">
          {data.n_analysts ?? 0} analista{data.n_analysts === 1 ? "" : "s"} ·{" "}
          <span className={clsx("rounded px-1 py-0.5", TONE_CLASS[reliabilityTone(data.reliability)])}>
            confiabilidade {data.reliability}
          </span>
        </p>
      </Card>
    </div>
  );
}

/** Distribuição das recomendações do mês atual (compra forte…venda forte). */
export function ConsensusDistributionCard({ data }: { data: ConsensusResponse }) {
  if (!data.current_distribution) return null;
  return (
    <Card className="p-4">
      <p className="mb-2 text-[10px] font-semibold uppercase tracking-wider text-muted">
        Distribuição das recomendações (mês atual)
      </p>
      <DistributionBar d={data.current_distribution} />
    </Card>
  );
}

/** Potencial de valorização/desvalorização vs. cada referência de alvo (médio/mediano/máx./mín.). */
export function ConsensusScenarioCard({ data }: { data: ConsensusResponse }) {
  return (
    <Card className="space-y-2 p-4">
      <p className="text-[10px] font-semibold uppercase tracking-wider text-muted">Potencial por cenário</p>
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        <div className="rounded-md bg-surface-2/40 p-2.5 text-center">
          <p className="text-[10px] text-muted">Vs. alvo médio</p>
          <p className="tnum text-[14px] font-medium text-primary">{pct(data.discount_vs_mean_pct)}</p>
        </div>
        <div className="rounded-md bg-surface-2/40 p-2.5 text-center">
          <p className="text-[10px] text-muted">Vs. alvo mediano</p>
          <p className="tnum text-[14px] font-medium text-primary">{pct(data.discount_vs_median_pct)}</p>
        </div>
        <div className="rounded-md bg-surface-2/40 p-2.5 text-center">
          <p className="text-[10px] text-muted">Vs. alvo mais otimista</p>
          <p className="tnum text-[14px] font-medium text-primary">{pct(data.discount_vs_high_pct)}</p>
        </div>
        <div className="rounded-md bg-surface-2/40 p-2.5 text-center">
          <p className="text-[10px] text-muted">Vs. alvo mais pessimista</p>
          <p className="tnum text-[14px] font-medium text-primary">{pct(data.discount_vs_low_pct)}</p>
        </div>
      </div>
    </Card>
  );
}

/** Alertas de confiabilidade + notas metodológicas/fonte — sempre por último. */
export function ConsensusFootnotes({ data }: { data: ConsensusResponse }) {
  return (
    <>
      {data.reliability_reasons.length > 0 && (
        <div className="rounded-[var(--radius-card)] border border-[var(--warn-bg)] bg-[var(--warn-bg)] px-4 py-2.5 text-[12px] leading-relaxed text-warn">
          {data.reliability_reasons.join(" · ")}
        </div>
      )}
      <div className="text-[10px] leading-relaxed text-muted">
        {data.notes.map((n) => (
          <p key={n}>{n}</p>
        ))}
        <p>
          Fonte: Yahoo Finance (não-oficial) · atualizado em {data.as_of} · metodologia{" "}
          {data.methodology_version ?? "—"}.
        </p>
      </div>
    </>
  );
}

export function ConsensusPanel({ ticker }: { ticker: string }) {
  const { data, isLoading, isError } = useCompanyConsensus(ticker);

  if (isLoading) return <LoadingCard rows={4} />;
  if (isError || !data) {
    return (
      <Card className="p-4 text-center text-[13px] text-muted">
        Sem cobertura de analistas (Yahoo Finance) para este ativo.
      </Card>
    );
  }

  return (
    <div className="space-y-3">
      <ConsensusSummaryCards data={data} />
      <ConsensusDistributionCard data={data} />
      <ConsensusScenarioCard data={data} />
      <ConsensusFootnotes data={data} />
    </div>
  );
}
