"use client";

import { useState } from "react";

import { clsx } from "clsx";

import { useCompanyFairValue, useCompanyFairValueDcf } from "@/lib/hooks";
import { fmtChangePct, fmtMetric, fmtPrice, fmtDate } from "@/lib/format";
import { Card, Tag } from "@/components/ui/primitives";
import { LoadingCard } from "@/components/ui/states";
import type { DcfScenarios } from "@/lib/types";

function bandTone(band: string | null): "pos" | "warn" | "neg" | "neutral" {
  if (!band) return "neutral";
  if (band === "Desconto elevado" || band === "Desconto muito atrativo") return "pos";
  if (band === "Desconto interessante" || band === "Desconto moderado") return "warn";
  if (band === "Próximo do valor justo") return "neutral";
  return "neg";
}

function MethodCard({
  label,
  value,
  hint,
}: {
  label: string;
  value: string;
  hint?: string;
}) {
  return (
    <div className="rounded-md bg-surface-2/40 p-3">
      <p className="text-[11px] text-muted">{label}</p>
      <p className="tnum text-[17px] font-medium text-primary">{value}</p>
      {hint && <p className="mt-0.5 text-[10px] text-muted">{hint}</p>}
    </div>
  );
}

function DcfRow({ label, scenarios, price }: { label: string; scenarios: DcfScenarios; price: number | null }) {
  const cells: [string, number | null][] = [
    ["Pessimista", scenarios.bear],
    ["Base", scenarios.base],
    ["Otimista", scenarios.bull],
  ];
  return (
    <div>
      <p className="mb-2 text-[10px] font-semibold uppercase tracking-wider text-muted">{label}</p>
      <div className="grid grid-cols-3 gap-2">
        {cells.map(([cellLabel, v]) => (
          <div key={cellLabel} className="rounded-md bg-surface-2/40 p-2.5 text-center">
            <p className="text-[10px] text-muted">{cellLabel}</p>
            <p className="tnum text-[15px] font-medium text-primary">{fmtPrice(v)}</p>
            {v != null && price != null && (
              <p className={clsx("tnum text-[10px]", v > price ? "text-pos" : "text-neg")}>
                {fmtChangePct(((v - price) / price) * 100)} vs. preço
              </p>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}

export function FairValuePanel({ ticker }: { ticker: string }) {
  const fv = useCompanyFairValue(ticker);
  const dcfMutation = useCompanyFairValueDcf(ticker);

  const [growthBear, setGrowthBear] = useState("");
  const [growthBase, setGrowthBase] = useState("");
  const [growthBull, setGrowthBull] = useState("");
  const [terminalGrowth, setTerminalGrowth] = useState("");

  if (fv.isLoading) return <LoadingCard rows={4} />;
  if (fv.isError || !fv.data) {
    return (
      <Card className="p-6 text-center text-[13px] text-muted">
        Sem dados suficientes para calcular o valor justo deste ativo ainda.
      </Card>
    );
  }

  const d = fv.data;
  const tone = bandTone(d.margin_of_safety_band);

  const recalc = () => {
    const toFraction = (s: string) => (s.trim() === "" ? undefined : Number(s) / 100);
    dcfMutation.mutate({
      growth_bear: toFraction(growthBear),
      growth_base: toFraction(growthBase),
      growth_bull: toFraction(growthBull),
      terminal_growth: toFraction(terminalGrowth),
    });
  };

  const customDcf = dcfMutation.data;

  return (
    <div className="space-y-4">
      {/* Resumo: preço, valor justo consolidado, margem de segurança */}
      <Card className="p-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="text-[10px] font-semibold uppercase tracking-wider text-muted">
              Valor Justo Consolidado
            </p>
            <p className="tnum text-[22px] font-semibold text-primary">
              {fmtPrice(d.consolidated_fair_value)}
            </p>
            <p className="text-[11px] text-muted">
              Preço atual {fmtPrice(d.price)} · {d.sector_class === "financial" ? "setor financeiro (só P/VP)" : "média dos métodos disponíveis"}
            </p>
          </div>
          <div className="text-right">
            <Tag tone={tone}>{d.margin_of_safety_band ?? "Sem dado"}</Tag>
            <p className="tnum mt-1 text-[18px] font-semibold text-primary">
              {fmtChangePct(d.margin_of_safety_pct)}
            </p>
            <p className="text-[10px] text-muted">margem de segurança</p>
          </div>
        </div>
      </Card>

      {/* Métodos individuais */}
      <Card className="p-4">
        <p className="mb-3 text-[10px] font-semibold uppercase tracking-wider text-muted">
          Métodos de valuation
        </p>
        <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
          <MethodCard label="Graham Number" value={fmtPrice(d.graham_fair_value)} />
          <MethodCard
            label="Fluxo de Caixa Livre (proxy Owner Earnings)"
            value={fmtMetric(d.owner_earnings, "currency")}
            hint={d.owner_earnings_yield != null ? `yield ${fmtMetric(d.owner_earnings_yield, "pct")}` : undefined}
          />
          <MethodCard label="Valor Justo · P/L setorial" value={fmtPrice(d.multiples.pl)} />
          <MethodCard label="Valor Justo · P/VP setorial" value={fmtPrice(d.multiples.pvp)} />
          <MethodCard label="Valor Justo · EV/EBITDA setorial" value={fmtPrice(d.multiples.ev_ebitda)} />
          <MethodCard
            label="WACC estimado"
            value={fmtMetric(d.wacc, "pct")}
            hint={d.terminal_growth != null ? `g perpetuidade ${fmtMetric(d.terminal_growth, "pct")}` : undefined}
          />
          <MethodCard
            label="Reverse DCF — crescimento implícito"
            value={fmtMetric(d.reverse_dcf_implied_growth, "pct")}
            hint="crescimento de FCF que o preço atual embute"
          />
        </div>
      </Card>

      {/* DCF — 3 cenários + premissas editáveis */}
      {d.sector_class === "non_financial" && (
        <Card className="p-4">
          <p className="mb-3 text-[10px] font-semibold uppercase tracking-wider text-muted">
            Fluxo de Caixa Descontado (DCF)
          </p>
          <DcfRow label="Premissas padrão" scenarios={d.dcf} price={d.price} />

          <div className="mt-4 border-t border-border-subtle pt-3">
            <p className="mb-2 text-[11px] text-secondary">
              Editar premissas de crescimento (% a.a.) e recalcular:
            </p>
            <div className="flex flex-wrap items-end gap-2">
              {[
                { label: "Pessimista", value: growthBear, set: setGrowthBear },
                { label: "Base", value: growthBase, set: setGrowthBase },
                { label: "Otimista", value: growthBull, set: setGrowthBull },
                { label: "Perpetuidade", value: terminalGrowth, set: setTerminalGrowth },
              ].map((f) => (
                <label key={f.label} className="flex flex-col gap-1">
                  <span className="text-[10px] text-muted">{f.label}</span>
                  <input
                    type="number"
                    step="0.1"
                    placeholder="%"
                    value={f.value}
                    onChange={(e) => f.set(e.target.value)}
                    className="w-20 rounded-md border border-border-subtle bg-surface-2/40 px-2 py-1 text-[13px] text-primary"
                  />
                </label>
              ))}
              <button
                onClick={recalc}
                disabled={dcfMutation.isPending}
                className="rounded-md bg-accent px-3 py-1.5 text-[12px] font-medium text-[var(--on-accent)] disabled:opacity-50"
              >
                {dcfMutation.isPending ? "Calculando…" : "Recalcular"}
              </button>
            </div>

            {customDcf && (
              <div className="mt-3">
                <DcfRow label="Resultado com as premissas editadas" scenarios={customDcf.dcf} price={customDcf.price} />
                <p className="mt-2 text-[11px] text-muted">
                  Margem de segurança (cenário base): {fmtChangePct(customDcf.margin_of_safety_base_pct)} ·{" "}
                  {customDcf.margin_of_safety_base_band ?? "—"}
                </p>
              </div>
            )}
            {dcfMutation.isError && (
              <p className="mt-2 text-[11px] text-neg">Não foi possível recalcular com essas premissas.</p>
            )}
          </div>
        </Card>
      )}

      {/* Explicabilidade */}
      <Card className="p-4">
        <p className="mb-2 text-[10px] font-semibold uppercase tracking-wider text-muted">
          Como foi calculado?
        </p>
        <ul className="list-inside list-disc space-y-1 text-[11px] text-secondary">
          {d.notes.map((n, i) => (
            <li key={i}>{n}</li>
          ))}
        </ul>
        <p className="mt-3 text-[10px] text-muted">
          Confiança: {d.confidence} · Atualizado em {fmtDate(d.as_of)} · Metodologia {d.methodology_version ?? "—"}
        </p>
      </Card>
    </div>
  );
}
