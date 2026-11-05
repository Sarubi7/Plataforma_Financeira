# Visão Geral, Escopo e Roadmap — Versão 1 (MVP)

## Produto

Plataforma de inteligência para investimentos (mercado brasileiro). Ajuda o
usuário a ir de **dado → informação → contexto → análise → insight → decisão**.

**Público:** investidor PF avançado, analista independente, assessor/consultor.

**Diferencial:** profundidade fundamentalista BR + gestão de risco de carteira +
explicabilidade total (fonte, data, metodologia). Zero dependência de dados pagos.

## Universo de ativos — dinâmico, construído das fontes (V1.1)

O universo é **montado das fontes** (`app/services/universe.py`), não fixo em
código. Uma ação entra se o Fundamentus a lista com liquidez > 0 ("efetivamente
negociada"). Números aproximados (2026-09):

| Camada | Conteúdo | Dados |
|---|---|---|
| 1 | ~55 ações/units não-financeiras líquidas | preço + histórico + **fundamentos próprios (CVM DFP)** + Fundamental Score |
| 2 | **~350 ações/units** (todas as negociadas na B3, incl. bancos) | preço + histórico + fundamentos do Fundamentus + Fundamental Score |
| FII | **~380 FIIs** (Fundamentus `fii_resultado.php`) | preço + histórico + DY / P/VP / valor de mercado |
| ETF | ~35 ETFs (curados, `data/seeds/etfs.csv`) | preço + histórico + técnico |
| BDR | ~50 BDRs líquidos (curados, `data/seeds/bdrs.csv`) | preço + histórico + técnico (sem fundamentos — empresas no exterior) |

Fontes do universo: Fundamentus (ações + FIIs, com filtro de liquidez) e CSVs
curados de ETF/BDR. `data/seeds/assets.csv` é uma camada de **overrides** curados
(nome, setor, tier) para os papéis do núcleo. Papéis que somem das fontes viram
`is_active=False` / `status='DELISTED'` — a linha e o histórico ficam.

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

| Fase | Entrega | Estado |
|---|---|---|
| **0 Fundação** | repo, backend, schema, Provider Layer, seed do universo, AppShell, Data Status | ✅ concluída |
| **1 Mercado & Dashboard** | Market Overview, Pulse, Map, Movimentos, What Changed; página Mercado | ✅ concluída |
| **2 Empresas & Fundamentos** | FundamentusProvider + CVMProvider (DFP anual) + FundamentalDataEngine, Stock Explorer, Página da Empresa, Screener, Fundamental Score, Comparador | ✅ concluída (55 empresas com cálculo próprio da CVM) |
| **3 Técnico** | TechnicalEngine (SMA/EMA/RSI/MACD/Bollinger), price chart interativo, Technical Dashboard + Insight | ✅ concluída |
| **4 Carteira** | CRUD, snapshots, performance vs. IBOV/CDI, composição | ✅ concluída (single-user) |
| **5 Risco** | RiskEngine (vol, Sharpe, drawdown, concentração, correlação, diversificação, Risk Score), Risk Center, Risk Alerts | ✅ concluída |
| **6 Watchlist & Polimento** | Watchlists, What Changed (mercado + watchlist), scheduler completo | ✅ concluída |
| **7 Carteira Quantitativa** | `model_portfolio` (média-variância / máx. Sharpe + filtro fundamentalista), endpoint `/model-portfolios/optimal`, página `/carteiras-modelo`, "criar carteira a partir do modelo" | ✅ concluída (V1.1) |
| **8 Universo completo da B3** | universo dinâmico (`build_universe`: Fundamentus ações+FIIs com filtro de liquidez + CSVs de ETF/BDR), enriquecimento de nome/setor via `detalhes.php`, mapa setorial Fundamentus→PIF, FII fundamentals, auto-refresh de preços no startup, botão "Atualizar" assíncrono | ✅ concluída (V1.1) |
| **9 Histórico da Carteira Quantitativa** | snapshots imutáveis (`model_portfolio_snapshots`), registro manual + automático a cada atualização, comparação A→B (entradas/saídas/giro), desempenho hipotético desde cada data vs IBOV/CDI, aba Histórico | ✅ concluída (V1.1) |
| **10 Comparar Carteiras** | `GET /portfolios/compare` (2–6 carteiras: resultado, volatilidade, Sharpe, beta, drawdown, concentração, sobreposição, correlação entre carteiras), página `/comparar-carteiras` com tabela, gráfico base 100 vs IBOV/CDI e risco×retorno | ✅ concluída (V1.1) |
| **11 Valor Justo e Margem de Segurança** | `ValuationEngine` (Graham, Owner Earnings, DCF 3 cenários + Reverse DCF, múltiplos setoriais), `company_valuations` (snapshot diário), `GET /companies/{ticker}/fair-value`, `POST .../fair-value/dcf` (premissas editáveis), `GET /valuation/ranking`, aba Valuation ampliada | ✅ concluída (V1.2) |
| **12 Carteira-referência (benchmark padrão)** | Carteira Quantitativa Ótima materializada como `Portfolio` real (`is_model_benchmark`), janela adaptativa de até 5 anos (piso ~2 anos), `POST /model-portfolios/optimal/sync-benchmark` (chamado a cada abertura da Dashboard e a cada atualização de dados), card na Dashboard, comparação pré-selecionada em "Comparar Carteiras" | ✅ concluída (V1.2) |
| **13 Carteiras de consultores** | Importa carteiras recomendadas (XP, BTG, Itaú, Bradesco, Genial etc.) de agregadores públicos (Mais Retorno, Suno) — parser best-effort com revisão obrigatória (`POST /external-portfolios/preview` → `.../import`), materializa como `Portfolio` real (`is_external_reference`), página `/carteiras-consultores`, aparece em "Comparar Carteiras" | ✅ concluída (V1.2) |
| **14 Consenso de Mercado & Preço Justo** | Preço-alvo e recomendações de analistas (Yahoo Finance) por ativo, desconto/prêmio sobre o consenso, classificação de confiabilidade, `GET /companies/{ticker}/consensus`, `GET /consensus/ranking`, `GET /consensus/summary`, aba "Consenso" na página da empresa, página `/consenso` com ranking e filtros | ✅ concluída (V1.2) |
| **15 Matriz de Oportunidades** | Cruza valor justo + consenso de analistas + presença nas carteiras monitoradas (usuário/modelo/consultores) + Fundamental Score numa classificação transparente (Oportunidade/Monitorar/Avaliar preço/Sem sinal), `GET /opportunities/matrix`, página `/oportunidades` com filtros e detalhamento por linha | ✅ concluída (V1.2) |

**MVP entregue.** Cada fase seguiu: planejar → implementar → validar → testar →
integrar. Tudo em `main`, ~96 testes de backend, `ruff` + `tsc` + `eslint` limpos.

### Incrementos futuros (V1.1+)
- ITR trimestral (de-cumulação) para histórico trimestral de fundamentos
- `BrapiProvider` (token gratuito) para as ~28 ações/BDRs sem preço no Yahoo
- Cálculo próprio (CVM) para além das ~55 empresas da Camada 1 (hoje o resto usa Fundamentus)
- FFO Yield, cap rate e vacância dos FIIs (hoje só DY / P/VP); fundamentos de BDR
- Aba "Resultados/Dividendos" da empresa; contexto histórico de valuation
- ~~Carteiras Modelo (quantitativas)~~ ✅ Fase 7; TWR com fluxo de caixa; Light mode
- Carteiras Modelo por regra (Qualidade / Dividendos / Valor); rebalanceamento e custos na otimização
- Notícias / Fatos Relevantes; mercado EUA; renda fixa; cripto; auth multiusuário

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
