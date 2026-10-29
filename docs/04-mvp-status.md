# MVP — status de entrega e checklist de aceite

Versão 1 concluída. Todas as fases mergeadas em `main`.

## Checklist de aceite por módulo

Critérios: **F**unciona · **D**ados reais · **Fo**nte · **T**imestamp · **E**rros
tratados · **L**oading · **V**azio · **R**esponsivo (desktop/tablet) · **Cl**aro

| Módulo | F | D | Fo | T | E | L | V | Cl | Observações |
|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|---|
| Dashboard | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | Overview, Pulse, Map, Movimentos, What Changed, Carteira, Risco |
| Mercado | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | BR oficial; internacional/commodities best-effort |
| Empresas / Screener | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | 92 ativos; filtros; favoritar |
| Página da Empresa | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | Visão Geral, Fundamentos (+histórico CVM), Valuation, Técnico |
| Análise Técnica | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | Candles, MM, RSI, MACD, leitura por regras |
| Comparador | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | 2 empresas |
| Carteira | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | Single-user; performance vs IBOV/CDI (hipotética) |
| Risk Center | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | Vol, Sharpe, drawdown, concentração, correlação, scores |
| Watchlist | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | Listas temáticas; movimentos no Dashboard |
| Status dos Dados | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | Última execução de cada job |
| Metodologia | ✅ | — | — | — | — | — | — | ✅ | Página estática |
| Comparar Carteiras (V1.1) | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | 2–6 carteiras; risco/retorno alinhados; aviso de viés de amostra |
| Carteira Quantitativa (V1.1) | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | Máx. Sharpe + filtro fundamentalista; disclaimer forte; "criar carteira do modelo" |

## Objetivo final da V1 (§109) — o usuário consegue:

1. Entender o mercado ✅ (Dashboard, Mercado)
2. Pesquisar empresas ✅ (Empresas, Screener, busca global)
3. Analisar empresas ✅ (Página da Empresa)
4. Avaliar fundamentos ✅ (Fundamentos — cálculo próprio CVM p/ Camada 1)
5. Avaliar valuation ✅ (aba Valuation)
6. Analisar gráficos ✅ (Análise Técnica)
7. Montar uma carteira ✅ (Carteira)
8. Acompanhar a performance ✅ (evolução vs. IBOV/CDI)
9. Analisar riscos ✅ (Risk Center)
10. Comparar empresas ✅ (Comparador)
11. Organizar ativos em watchlists ✅ (Watchlist)

Tudo com dados reais de fontes gratuitas/públicas/oficiais + cálculos próprios.

## Fontes em produção

| Dado | Fonte | Tipo |
|---|---|---|
| Selic, CDI, câmbio PTAX | Banco Central — API SGS | oficial |
| IPCA | IBGE — API SIDRA | oficial |
| Cadastro + demonstrações (DFP) | CVM — dados.cvm.gov.br | oficial |
| Preços, índices, market cap | Yahoo Finance (`yfinance`) | não-oficial |
| Universo de ações e FIIs (+ filtro de liquidez) | Fundamentus (`resultado.php`, `fii_resultado.php`) | não-oficial |
| Indicadores fundamentalistas (bootstrap/FII/bancos) | Fundamentus | não-oficial |
| Universo de ETFs e BDRs | curadoria (`data/seeds/etfs.csv`, `bdrs.csv`) | curado |
| Indicadores, múltiplos, técnico, risco, scores | Cálculo interno | derivado |

## Números (após V1.1 — universo completo da B3)

- **~865 ativos** no universo: ~400 ações/units, ~380 FIIs, ~35 ETFs, ~50 BDRs
  (montado das fontes, com filtro de liquidez > 0)
- 55 empresas com fundamento calculado da CVM (8 anos de DFP cada); ~350 ações
  com indicadores do Fundamentus + Fundamental Score
- ~2,1 milhões de barras de preço diário
- ~96 testes de backend; `ruff` + `tsc` + `eslint` limpos
- 11 fases (0–10), tudo em `main`
