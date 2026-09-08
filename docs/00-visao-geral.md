# Visão Geral, Escopo e Roadmap — Versão 1 (MVP)

## Produto

Plataforma de inteligência para investimentos (mercado brasileiro). Ajuda o
usuário a ir de **dado → informação → contexto → análise → insight → decisão**.

**Público:** investidor PF avançado, analista independente, assessor/consultor.

**Diferencial:** profundidade fundamentalista BR + gestão de risco de carteira +
explicabilidade total (fonte, data, metodologia). Zero dependência de dados pagos.

## Universo de ativos — em camadas (dinâmico, expansível)

| Camada | Conteúdo | Dados |
|---|---|---|
| 1 | ~50–70 ações/units não-financeiras líquidas | preço + histórico + fundamentos completos (CVM) + indicadores + Fundamental Score |
| 2 | ~50–80 ações incl. bancos | preço + histórico + fundamentos parciais (Fundamentus + CVM) |
| 2-FII | ~20–30 FIIs | preço + histórico + fundamentos de FII (Fundamentus) |
| 3 | ETFs, BDRs | preço + histórico + técnico apenas |

O número de ativos **não** é fixo em código — vem de `data/seeds/` e da tabela `assets`.

## Escopo da Versão 1

### Implementar agora

- **Infra:** Data Provider Layer, banco + snapshots históricos, worker de ingestão
  (agendado + botão "Atualizar"), cache histórico, fallback, Data Status, Data
  Quality gate, auth simples (email+senha).
- **M1 Dashboard:** Market Overview, Market Pulse (dado × leitura separados),
  Market Map (heatmap), Minha Carteira (resumo), Risk Alerts, What Changed,
  Principais Movimentos.
- **M2 Mercado:** índices BR (IBOV, IFIX), USD/BRL PTAX, Selic, CDI, IPCA;
  internacional/commodities *best-effort* (S&P 500, Nasdaq, VIX, ouro, petróleo).
- **M3 Empresas:** Stock Explorer (tabela + filtros + busca + favoritar),
  Screener básico (combinar critérios numéricos).
- **M4 Página da Empresa:** Header, Company Snapshot (com "Como foi calculado?"),
  tabs Visão Geral, Fundamentos, Valuation, Técnico (Resultados/Dividendos parciais).
- **M5 Análise Técnica:** price chart interativo (linha + candle), volume, zoom;
  SMA/EMA, RSI, MACD, Bollinger; Technical Dashboard + Insight por regras.
- **M6 Carteira:** CRUD de posições, header de KPIs, evolução vs. IBOV e CDI,
  composição (treemap + setor), tabela de posições.
- **M7 Risk Center:** volatilidade, Sharpe, max drawdown (+ underwater),
  concentração (+ alertas), matriz de correlação, Diversification Indicator,
  Risk Score — todos com metodologia exposta.
- **M8 Comparador:** 2 empresas lado a lado.
- **M9 Watchlist:** criar listas, adicionar/remover, acompanhar.
- **Transversais:** Design System dark-first, 5 estados por página
  (loading/success/empty/error/stale), timestamp + fonte em todo dado,
  disclaimer jurídico, página `/metodologia`, responsivo desktop → tablet.

### Implementar depois (V1.1+)

Carteiras Modelo (quantitativas), Light mode, Notícias/Fatos Relevantes, mercado
EUA e outros, renda fixa, fundos, cripto, fundamentos completos de
bancos/seguradoras, alertas/notificações, TWR com fluxo de caixa, OR no screener,
backtest, risco avançado (EWMA/VaR/fatores), comparador 3+, otimização de carteira.

## Roadmap por fases

| Fase | Entrega | Critério de saída |
|---|---|---|
| **0 Fundação** | repo, backend, schema, Provider Layer (BACEN, IBGE, Yahoo, Fundamentus), seed do universo, AppShell, Data Status | ingestão de preços + macro roda agendada e on-demand; timestamps aparecem |
| **1 Mercado & Dashboard** | Market Overview, Pulse, Map, Movimentos, What Changed; página Mercado | Dashboard responde "como está o mercado" com dados reais + fonte + timestamp |
| **2 Empresas & Fundamentos** | CVMProvider + parser DFP/ITR + de-cumulação, FundamentalDataEngine, Stock Explorer, Página da Empresa, Screener, Fundamental Score, Comparador | ≥ 50 empresas Camada 1 com indicadores + histórico; "Como foi calculado?" ok |
| **3 Técnico** | TechnicalEngine, price chart interativo, Technical Dashboard + Insight | gráfico + 3 indicadores + leitura por regras |
| **4 Carteira** | CRUD, snapshots, performance vs. IBOV/CDI, composição | usuário cria carteira e vê evolução vs. benchmarks |
| **5 Risco** | RiskEngine completo, Risk Center, Risk Alerts | métricas com metodologia exposta; estados de dados insuficientes |
| **6 Watchlist & Polimento** | Watchlists, What Changed (carteira+watchlist), Dividendos/Resultados parciais, acessibilidade, hardening de providers | checklist de aceite verde em todas as telas V1 |

Cada fase: **planejar → implementar → validar → testar → integrar**. Não avança com
a anterior quebrada. Preserva o que já funciona.

## Critérios de aceite (por funcionalidade)

Funciona? · Usa dados reais? · Tem fonte? · Tem timestamp? · Trata erros? · Tem
estado de loading? · Tem estado sem dados? · É responsiva (desktop/tablet)? ·
É visualmente clara?

## Riscos principais

| Risco | Nível | Mitigação |
|---|---|---|
| Yahoo/Fundamentus quebram ou bloqueiam | 🔴 | provider trocável, cache agressivo, fallback para snapshot, brapi como alternativa |
| Normalização de fundamentos CVM estoura o cronograma | 🔴 | camadas, Fundamentus como bootstrap/cross-check, parser incremental, "confidence" por campo |
| Escopo inflado | 🔴 | escopo cortado acima, placeholders honestos, gate por fase |
| Dado errado exibido como certo | 🔴 | Data Quality gate, checks de sanidade, golden tests, `confidence`, revisão manual da Camada 1 |
| Análise vista como recomendação (CVM) | 🟡 | disclaimer, linguagem factual, sem "compre/venda", sem preço-alvo |
