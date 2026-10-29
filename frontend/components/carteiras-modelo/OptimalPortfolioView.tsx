"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import {
  Cell,
  Legend,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { api } from "@/lib/api";
import { useCreateSnapshot, useOptimalPortfolio } from "@/lib/hooks";
import { fmtDate, fmtNumber, fmtPrice } from "@/lib/format";
import { Card } from "@/components/ui/primitives";
import { ScoreBadge } from "@/components/ui/ScoreBadge";
import { EmptyState, ErrorState, LoadingCard } from "@/components/ui/states";

const BARS = [
  "var(--accent)",
  "#6366f1",
  "#0ea5e9",
  "#14b8a6",
  "#22c55e",
  "#eab308",
  "#f97316",
  "#ec4899",
];

function pct(v: number | null | undefined, d = 2) {
  return v == null ? "—" : `${fmtNumber(v, d)}%`;
}

export function OptimalPortfolioView() {
  const [assets, setAssets] = useState(12);
  const [lookback, setLookback] = useState(504);
  const { data, isLoading, isError, error, refetch } = useOptimalPortfolio(assets, lookback);
  const register = useCreateSnapshot();

  if (isLoading) return <LoadingCard rows={6} />;
  if (isError) return <ErrorState error={error} onRetry={() => refetch()} />;
  if (!data) return null;

  return (
    <div className="space-y-4">
      <Card className="flex flex-wrap items-end gap-4 p-4">
        <label className="flex flex-col gap-1">
          <span className="text-[10px] uppercase text-muted">Nº de ativos</span>
          <select
            value={assets}
            onChange={(e) => setAssets(Number(e.target.value))}
            className="rounded-md border border-border-subtle bg-inset px-3 py-1.5 text-[13px]"
          >
            {[10, 12, 14, 15].map((n) => (
              <option key={n} value={n}>
                {n}
              </option>
            ))}
          </select>
        </label>
        <label className="flex flex-col gap-1">
          <span className="text-[10px] uppercase text-muted">Janela de histórico</span>
          <select
            value={lookback}
            onChange={(e) => setLookback(Number(e.target.value))}
            className="rounded-md border border-border-subtle bg-inset px-3 py-1.5 text-[13px]"
          >
            <option value={252}>1 ano</option>
            <option value={504}>2 anos</option>
            <option value={756}>3 anos</option>
            <option value={1260}>5 anos</option>
          </select>
        </label>
        <p className="text-[11px] text-muted">
          {data.data_ok
            ? `${data.n_holdings} ativos · pool de ${data.n_pool} candidatas · ${data.lookback_days} pregões até ${fmtDate(data.as_of)}`
            : ""}
        </p>
        {data.data_ok && (
          <div className="ml-auto flex items-center gap-2">
            {register.isSuccess && (
              <span className="text-[11px] text-muted">
                {register.data.created
                  ? `Registrado (#${register.data.snapshot.id}) ✓`
                  : "Já registrado — carteira idêntica no histórico"}
              </span>
            )}
            {register.isError && <span className="text-[11px] text-neg">Falha ao registrar</span>}
            <button
              onClick={() => register.mutate({ assets, lookback })}
              disabled={register.isPending}
              title="Guarda uma foto imutável desta carteira para comparar depois"
              className="rounded-md border border-border-subtle bg-surface-2 px-3 py-1.5 text-[13px] font-medium text-secondary hover:border-border-strong hover:text-primary disabled:opacity-60"
            >
              {register.isPending ? "Registrando…" : "Registrar no histórico"}
            </button>
          </div>
        )}
      </Card>

      <div className="rounded-[var(--radius-card)] border border-[var(--warn-bg)] bg-[var(--warn-bg)] px-4 py-2.5 text-[12px] leading-relaxed text-warn">
        <strong>Modelo quantitativo, não recomendação.</strong> Os retornos esperados são
        estimativas com erro elevado (média histórica encolhida + inclinação pelo Fundamental
        Score). Desempenho passado não garante resultado futuro. Não constitui recomendação de
        investimento nem consultoria de valores mobiliários.
      </div>

      {!data.data_ok ? (
        <Card>
          <EmptyState message={data.note ?? "Não foi possível montar a carteira agora."} />
        </Card>
      ) : (
        <>
          <div className="grid gap-3 sm:grid-cols-3">
            <Metric label="Retorno esperado (a.a.)" value={pct(data.expected_return_pct)} />
            <Metric label="Volatilidade esperada (a.a.)" value={pct(data.expected_volatility_pct)} />
            <Metric
              label="Índice de Sharpe esperado"
              value={fmtNumber(data.expected_sharpe, 2)}
              sub={`sobre CDI ${pct(data.risk_free_annual_pct)}`}
            />
          </div>

          <Card className="p-4">
            <p className="mb-3 text-[10px] font-semibold uppercase tracking-wider text-muted">
              Alocação sugerida
            </p>
            <div className="overflow-x-auto">
              <table className="w-full text-[13px]">
                <thead className="text-[11px] uppercase tracking-wide text-muted">
                  <tr className="border-b border-border-subtle">
                    <th className="py-2 text-left font-medium">Ativo</th>
                    <th className="py-2 text-left font-medium">Setor</th>
                    <th className="py-2 text-right font-medium">Peso</th>
                    <th className="py-2 text-right font-medium">Score</th>
                    <th className="py-2 text-right font-medium">Ret. esp.</th>
                    <th className="py-2 text-right font-medium">Contrib. risco</th>
                    <th className="py-2 text-right font-medium">Preço</th>
                  </tr>
                </thead>
                <tbody>
                  {data.holdings.map((h) => (
                    <tr key={h.ticker} className="border-b border-border-subtle/60">
                      <td className="py-2 font-medium text-primary">{h.ticker}</td>
                      <td className="py-2 text-secondary">{h.sector ?? "—"}</td>
                      <td className="tnum py-2 text-right font-medium text-primary">
                        {fmtNumber(h.weight_pct, 1)}%
                      </td>
                      <td className="py-2 text-right">
                        <ScoreBadge score={h.fundamental_score} />
                      </td>
                      <td className="tnum py-2 text-right text-secondary">
                        {pct(h.expected_return_pct, 1)}
                      </td>
                      <td className="tnum py-2 text-right text-secondary">
                        {fmtNumber(h.risk_contribution_pct, 1)}%
                      </td>
                      <td className="tnum py-2 text-right text-secondary">{fmtPrice(h.price)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="mt-3 flex flex-wrap gap-1.5">
              {data.holdings.map((h, i) => (
                <span
                  key={h.ticker}
                  className="tnum rounded px-1.5 py-0.5 text-[10px] text-white"
                  style={{ background: BARS[i % BARS.length] }}
                >
                  {h.ticker} {fmtNumber(h.weight_pct, 0)}%
                </span>
              ))}
            </div>
          </Card>

          <div className="grid gap-3 lg:grid-cols-2">
            <Card className="p-4">
              <p className="mb-3 text-[10px] font-semibold uppercase tracking-wider text-muted">
                Peso por setor
              </p>
              <div className="space-y-1.5">
                {data.sector_weights.map((s) => (
                  <div key={s.sector} className="flex items-center gap-2 text-[12px]">
                    <span className="w-40 shrink-0 truncate text-secondary">{s.sector}</span>
                    <div className="h-2 flex-1 overflow-hidden rounded bg-inset">
                      <div
                        className="h-full bg-accent"
                        style={{ width: `${Math.min(100, s.weight_pct * 3)}%` }}
                      />
                    </div>
                    <span className="tnum w-12 text-right text-primary">
                      {fmtNumber(s.weight_pct, 1)}%
                    </span>
                  </div>
                ))}
              </div>
              <p className="mt-2 text-[11px] text-muted">
                Correlação média entre os ativos: {fmtNumber(data.avg_correlation, 2)} · teto de 15%
                por ativo e 30% por setor.
              </p>
            </Card>

            <Card className="p-4">
              <p className="mb-2 text-[10px] font-semibold uppercase tracking-wider text-muted">
                Fronteira eficiente (risco × retorno esperado)
              </p>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <ScatterChart margin={{ top: 8, right: 12, bottom: 4, left: 0 }}>
                    <XAxis
                      type="number"
                      dataKey="volatility_pct"
                      name="Volatilidade"
                      unit="%"
                      tick={{ fontSize: 10, fill: "var(--text-muted)" }}
                      axisLine={{ stroke: "var(--border-subtle)" }}
                      tickLine={false}
                      domain={["dataMin - 1", "dataMax + 1"]}
                    />
                    <YAxis
                      type="number"
                      dataKey="return_pct"
                      name="Retorno esp."
                      unit="%"
                      width={44}
                      tick={{ fontSize: 10, fill: "var(--text-muted)" }}
                      axisLine={false}
                      tickLine={false}
                      domain={["dataMin - 1", "dataMax + 1"]}
                    />
                    <Tooltip
                      contentStyle={{
                        background: "var(--bg-surface)",
                        border: "1px solid var(--border-strong)",
                        borderRadius: 8,
                        fontSize: 12,
                      }}
                      formatter={(v: number) => `${v.toFixed(1)}%`}
                    />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                    <Scatter name="Fronteira" data={data.frontier} fill="var(--text-muted)" />
                    <Scatter
                      name="Carteira ótima"
                      data={[
                        {
                          volatility_pct: data.expected_volatility_pct,
                          return_pct: data.expected_return_pct,
                        },
                      ]}
                      fill="var(--accent)"
                    >
                      <Cell />
                    </Scatter>
                  </ScatterChart>
                </ResponsiveContainer>
              </div>
            </Card>
          </div>

          <Card className="p-4">
            <p className="mb-3 text-[10px] font-semibold uppercase tracking-wider text-muted">
              Comparação (mesmos ativos, pesos diferentes)
            </p>
            <div className="overflow-x-auto">
              <table className="w-full text-[13px]">
                <thead className="text-[11px] uppercase tracking-wide text-muted">
                  <tr className="border-b border-border-subtle">
                    <th className="py-2 text-left font-medium">Estratégia</th>
                    <th className="py-2 text-right font-medium">Retorno esp.</th>
                    <th className="py-2 text-right font-medium">Volatilidade</th>
                    <th className="py-2 text-right font-medium">Sharpe</th>
                  </tr>
                </thead>
                <tbody>
                  {data.comparison.map((c) => (
                    <tr key={c.label} className="border-b border-border-subtle/60">
                      <td className="py-2 text-secondary">{c.label}</td>
                      <td className="tnum py-2 text-right">{pct(c.return_pct, 1)}</td>
                      <td className="tnum py-2 text-right">{pct(c.volatility_pct, 1)}</td>
                      <td className="tnum py-2 text-right font-medium text-primary">
                        {fmtNumber(c.sharpe, 2)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>

          <Methodology data={data} />
          <ApplyBox assets={assets} lookback={lookback} />
        </>
      )}
    </div>
  );
}

function Metric({ label, value, sub }: { label: string; value: string; sub?: string }) {
  return (
    <Card className="p-4">
      <p className="text-[10px] uppercase tracking-wider text-muted">{label}</p>
      <p className="tnum mt-1 text-xl font-semibold text-primary">{value}</p>
      {sub && <p className="mt-0.5 text-[11px] text-muted">{sub}</p>}
    </Card>
  );
}

function Methodology({ data }: { data: { methodology_version: string } }) {
  const [open, setOpen] = useState(false);
  return (
    <Card className="p-4">
      <button
        onClick={() => setOpen((v) => !v)}
        className="text-[12px] font-medium text-accent hover:underline"
      >
        {open ? "ocultar" : "como esta carteira foi montada?"}
      </button>
      {open && (
        <div className="mt-3 space-y-2 text-[12px] leading-relaxed text-secondary">
          <p>
            <strong>1. Pool de candidatas.</strong> Ações e units ativas com liquidez suficiente
            (volume financeiro médio ≥ R$ 3 mi/dia) que passam num filtro de qualidade (lucro 12m
            &gt; 0, margem líquida &gt; 0, ROE &gt; 0, dívida líquida/EBITDA ≤ 4) e têm Fundamental
            Score. Ordenadas pelo score, ficam as 40 melhores.
          </p>
          <p>
            <strong>2. Risco (covariância).</strong> Matriz de covariância anualizada dos retornos
            diários (Adj Close) na janela escolhida, com encolhimento de 15% para a diagonal
            (reduz ruído de estimativa).
          </p>
          <p>
            <strong>3. Retorno esperado.</strong> Excesso sobre o CDI = 40% da média histórica
            (encolhida 60% para a média do grupo) + 60% de uma inclinação pelo percentil do
            Fundamental Score (score mais alto → até +5% a.a.; mais baixo → até −5% a.a.). É uma
            estimativa, não uma previsão.
          </p>
          <p>
            <strong>4. Otimização.</strong> Uma primeira otimização ranqueia o pool; ficam os N
            maiores (N = número-alvo). A carteira final maximiza o Índice de Sharpe esperado
            (SLSQP, multi-start) com soma 100%, <strong>piso de 3% e teto de 15% por ativo</strong>{" "}
            e teto de 30% por setor — o piso garante a diversificação mínima.
          </p>
          <p>
            <strong>5. Contribuição ao risco.</strong> wᵢ·(Σw)ᵢ normalizada — quanto cada ativo
            adiciona à variância da carteira.
          </p>
          <p className="text-muted">
            Metodologia {data.methodology_version}. Fórmulas completas em{" "}
            <a href="/metodologia" className="text-accent hover:underline">
              Metodologia
            </a>
            . Custos, impostos e rebalanceamento não são modelados.
          </p>
        </div>
      )}
    </Card>
  );
}

function ApplyBox({ assets, lookback }: { assets: number; lookback: number }) {
  const router = useRouter();
  const [name, setName] = useState("Carteira Quantitativa Ótima");
  const [amount, setAmount] = useState(10000);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  async function apply() {
    setBusy(true);
    setErr(null);
    try {
      const p = await api.applyOptimalPortfolio({ name: name.trim(), amount, assets, lookback });
      router.push(`/carteira/${p.id}`);
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Não foi possível criar a carteira.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card className="space-y-3 p-4">
      <p className="text-[13px] font-semibold text-primary">Criar uma carteira a partir deste modelo</p>
      <p className="text-[12px] text-muted">
        As quantidades são calculadas pelo valor informado e pelo preço mais recente de cada ativo
        (compra apenas de lotes inteiros — a alocação real pode divergir um pouco dos pesos-alvo).
      </p>
      <div className="flex flex-wrap items-end gap-3">
        <label className="flex flex-col gap-1">
          <span className="text-[10px] uppercase text-muted">Nome</span>
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            className="w-64 rounded-md border border-border-subtle bg-inset px-3 py-1.5 text-[13px]"
          />
        </label>
        <label className="flex flex-col gap-1">
          <span className="text-[10px] uppercase text-muted">Valor a alocar (R$)</span>
          <input
            type="number"
            min={1000}
            step={1000}
            value={amount}
            onChange={(e) => setAmount(Number(e.target.value))}
            className="w-40 rounded-md border border-border-subtle bg-inset px-3 py-1.5 text-[13px]"
          />
        </label>
        <button
          onClick={apply}
          disabled={busy || !name.trim() || amount <= 0}
          className="rounded-md bg-accent px-3 py-1.5 text-[13px] font-medium text-white disabled:opacity-60"
        >
          {busy ? "Criando…" : "Criar carteira"}
        </button>
      </div>
      {err && <p className="text-[12px] text-neg">{err}</p>}
    </Card>
  );
}
