import { Card } from "@/components/ui/primitives";

export const metadata = { title: "Metodologia — PIF" };

function Block({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <Card className="p-5">
      <h2 className="mb-3 text-[15px] font-semibold tracking-tight text-primary">{title}</h2>
      <div className="space-y-2 text-[13px] leading-relaxed text-secondary">{children}</div>
    </Card>
  );
}

function F({ children }: { children: React.ReactNode }) {
  return (
    <code className="rounded bg-inset px-1.5 py-0.5 font-mono text-[12px] text-primary">
      {children}
    </code>
  );
}

export default function MetodologiaPage() {
  return (
    <div className="space-y-5">
      <header>
        <h1 className="text-xl font-semibold tracking-tight">Metodologia</h1>
        <p className="text-[13px] text-muted">
          Como cada número é calculado. Versão da metodologia: <strong>2026.1</strong>. Referência
          completa: <span className="font-mono">docs/01-metodologia.md</span>.
        </p>
      </header>

      <Block title="Fontes de dados">
        <ul className="list-disc space-y-1 pl-5">
          <li>
            <strong>Macro (oficial):</strong> Selic, CDI e câmbio PTAX do Banco Central (API SGS);
            IPCA do IBGE (API SIDRA).
          </li>
          <li>
            <strong>Preços e índices:</strong> Yahoo Finance (não-oficial, sem SLA). Internacionais
            e commodities são best-effort.
          </li>
          <li>
            <strong>Cálculo interno:</strong> todos os indicadores, múltiplos, retorno, risco e
            scores. Dado ausente é exibido como &quot;DADO NÃO DISPONÍVEL&quot; — nunca estimado.
          </li>
        </ul>
      </Block>

      <Block title="Retorno e variação">
        <p>
          Retorno diário: <F>r_t = P_t / P_&#123;t-1&#125; − 1</F> sobre o preço ajustado por
          proventos e desdobramentos.
        </p>
        <p>
          Acumulado do período: <F>Π(1 + r_t) − 1</F>. Anualizado:{" "}
          <F>(V_final / V_inicial)^(252 / n_pregões) − 1</F>.
        </p>
      </Block>

      <Block title="Pulso do mercado">
        <p>
          Regras determinísticas e explícitas. <strong>Dados</strong> e <strong>leitura</strong> são
          sempre apresentados separadamente. Só há leitura se a renda variável (Ibovespa) teve base
          e alguma regra atingiu o limiar.
        </p>
        <ul className="list-disc space-y-1 pl-5">
          <li>Renda variável: Ibovespa acima/abaixo de ±0,5% no dia.</li>
          <li>Câmbio: USD/BRL acima/abaixo de ±0,5%.</li>
          <li>Volatilidade: VIX ≥ 20 (elevada), ≤ 15 (baixa), entre (moderada).</li>
        </ul>
        <p>Sem previsões, sem recomendações.</p>
      </Block>

      <Block title="Indicadores fundamentalistas (Fase 2)">
        <p>
          Calculados a partir de demonstrações da CVM. TTM = soma dos 4 últimos trimestres.
        </p>
        <ul className="list-disc space-y-1 pl-5">
          <li>
            ROE = <F>Lucro Líquido TTM / Patrimônio Líquido médio</F>
          </li>
          <li>
            ROIC = <F>EBIT × (1 − alíquota efetiva) / (Dívida Bruta + PL − Caixa)</F>
          </li>
          <li>
            Dívida Líquida / EBITDA = <F>(Dívida Bruta − Caixa) / EBITDA TTM</F>
          </li>
        </ul>
        <p>
          Valuation: comparação sempre com a própria média histórica —{" "}
          <em>&quot;o múltiplo atual está X% abaixo da média de 5 anos&quot;</em>, nunca &quot;está
          barato&quot;.
        </p>
      </Block>

      <Block title="Risco de carteira (Fase 5)">
        <ul className="list-disc space-y-1 pl-5">
          <li>
            Volatilidade anualizada: <F>desvio-padrão(r_t) × √252</F>
          </li>
          <li>
            Sharpe: <F>(retorno_ann − taxa livre de risco) / volatilidade_ann</F>
          </li>
          <li>
            Max Drawdown: <F>min(V_t / máx(V_0..V_t) − 1)</F>
          </li>
          <li>Concentração: soma dos maiores pesos e HHI (Σ pesoᵢ²).</li>
        </ul>
      </Block>
    </div>
  );
}
