"use client";

import { useCompanyScore } from "@/lib/hooks";
import { fmtMetric } from "@/lib/format";
import { Card } from "@/components/ui/primitives";
import { ScoreBadge } from "@/components/ui/ScoreBadge";

const INPUT_LABEL: Record<string, string> = {
  roe: "ROE",
  roic: "ROIC",
  net_margin: "Margem Líquida",
  revenue_cagr_5y: "Cresc. Receita 5a",
  net_debt_ebitda: "Dívida Líq./EBITDA",
  current_ratio: "Liquidez Corrente",
};

export function ScorePanel({ ticker }: { ticker: string }) {
  const { data, isLoading, isError } = useCompanyScore(ticker);

  if (isLoading) return <div className="skeleton h-40 rounded-[var(--radius-card)]" />;
  if (isError || !data)
    return (
      <Card className="p-4 text-[13px] text-muted">
        Fundamental Score ainda não calculado para {ticker}.
      </Card>
    );

  return (
    <Card className="p-4">
      <div className="mb-3 flex items-center gap-3">
        <ScoreBadge score={data.score} size="lg" />
        <div>
          <p className="text-[14px] font-semibold text-primary">Fundamental Score · {data.band}</p>
          <p className="text-[11px] text-muted">
            metodologia {data.methodology_version} · percentis sobre o universo com dado
          </p>
        </div>
      </div>
      <div className="space-y-2">
        {data.components.map((c) => (
          <div key={c.pillar} className="rounded-md bg-surface-2/40 p-2.5">
            <div className="flex items-center justify-between text-[12px]">
              <span className="text-secondary">
                {c.pillar} <span className="text-muted">(peso {Math.round(c.weight * 100)}%)</span>
              </span>
              <span className="tnum font-medium text-primary">
                {c.normalized == null ? "sem dado" : `${Math.round(c.normalized)}/100`}
              </span>
            </div>
            {c.normalized != null && (
              <div className="mt-1 h-1.5 overflow-hidden rounded bg-inset">
                <div
                  className="h-full bg-accent"
                  style={{ width: `${Math.max(2, Math.min(100, c.normalized))}%` }}
                />
              </div>
            )}
            <div className="mt-1 flex flex-wrap gap-x-3 text-[10px] text-muted">
              {Object.entries(c.inputs).map(([k, v]) => (
                <span key={k}>
                  {INPUT_LABEL[k] ?? k}:{" "}
                  <span className="tnum text-secondary">
                    {v == null ? "—" : fmtMetric(v, k.includes("ratio") || k.includes("ebitda") ? "ratio" : "pct")}
                  </span>
                </span>
              ))}
            </div>
          </div>
        ))}
      </div>
      {data.note && <p className="mt-3 text-[10px] text-muted">{data.note}</p>}
    </Card>
  );
}
