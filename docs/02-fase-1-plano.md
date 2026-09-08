# Fase 1 — Dashboard + Mercado (plano)

**Branch:** `fase-1-dashboard-mercado`
**Objetivo:** o usuário abre a plataforma e entende, com dados reais e fonte,
como está o mercado hoje e o que mudou.

## Backend

### 1.1 Providers
- **`IBGEProvider`** (API SIDRA): IPCA mensal e acumulado 12m. Fonte primária de
  inflação; cross-check do BACEN. Registrado como `MacroDataProvider` secundário.
- **`YahooFinanceProvider`** (`yfinance`): `get_quote`, `get_history`,
  `get_asset_info`. Mapa código interno → símbolo Yahoo para índices
  (`IBOV→^BVSP`, `SP500→^GSPC`, `NASDAQ→^IXIC`, `DOW→^DJI`, `VIX→^VIX`,
  `USDBRL→BRL=X`, `GOLD→GC=F`, `WTI→CL=F`; IFIX a validar). `capabilities()`:
  intraday limitado, adjusted=True. Rate limiting + cache. Registrado como
  `MarketDataProvider` primário. `brapi` continua stub para Fase 2.

### 1.2 Ingestão de índices e commodities
- `market_indicators` ganha categorias `index` e `commodity`.
- `refresh_market_indices(db)` via YahooProvider → `market_indicator_history` +
  `latest`. Internacional/commodities são *best-effort*: falha vira `PARTIAL`.
- Calendário de pregão B3 (`data/seeds/b3_holidays.csv` + helper `is_trading_day`).
- `POST /data/refresh` passa a cobrir macro + índices; scheduler ganha o job.

### 1.3 Market Pulse (engine de regras)
- `app/engines/market_pulse.py`: regras transparentes → `{ dados: [...],
  leitura: "..." }` **sempre separados**. Sem leitura se nenhuma regra bate o
  limiar. Versionado (`methodology_version`). Nunca “prevê”.

### 1.4 Universo de ativos + preços (fundação também das Fases 2–3)
- `data/seeds/assets.csv` (~120–150: ações do IBrX + FIIs do IFIX + ETFs + BDRs)
  e `data/seeds/sectors.csv` (taxonomia própria versionada).
- `scripts/manage.py seed-assets`.
- `refresh_prices(db, tickers=None)` via YahooProvider → `asset_price_history` +
  `asset_price_latest`, incremental; market cap por `get_asset_info` (shares do
  Yahoo por ora; shares da CVM na Fase 2).
- Data Quality: outlier de preço (variação diária > 50% sem evento), data futura,
  gaps de série → `data_quality_issues`.

### 1.5 Endpoints
- `GET /market/overview` — IBOV, IFIX, USD/BRL, Selic, S&P 500 + sparkline 30d.
- `GET /market/pulse` — dados + leitura.
- `GET /market` — Brasil / Internacional / Commodities agrupados, com histórico.
- `GET /market/movers?period=1d` — maiores altas, quedas, volume.
- `GET /market/map?period=1d` — heatmap (tamanho = market cap, cor = variação %).
- `GET /market/what-changed` — hoje vs. pregão anterior (degrada se faltar histórico).
- `GET /assets`, `GET /assets/{ticker}/prices` (básico).

## Frontend (novo — `frontend/`)

### 1.6 Scaffold
Next.js 14 (App Router) + TypeScript + Tailwind + tokens CSS (dark-first, light
preparado). TanStack Query. Cliente de API tipado que entende `DataEnvelope`.
`NEXT_PUBLIC_API_URL`.

### 1.7 AppShell + Design System
- Sidebar fixa (itens não prontos = selo “Em desenvolvimento”, sem página falsa).
- Topbar: logo/nome · GlobalSearch (Ctrl+K) · botão 🔄 Atualizar (chama
  `POST /data/refresh`) · timestamp da última atualização · perfil (placeholder).
- Componentes: `MetricCard`, `MarketIndicatorCard`, `Sparkline`, `InsightCard`
  (áreas Dados/Leitura), `DataStatusBadge` (fonte + as_of + confidence),
  `Heatmap`, `DataTable`, `EmptyState` / `ErrorState` / `StaleBanner`, `Tooltip`,
  `ThemeToggle`.

### 1.8 Páginas
- `/` **Dashboard**: Market Overview, Market Pulse, Market Map, Principais
  Movimentos, What Changed. Blocos “Minha Carteira” e “Risk Alerts” = placeholder
  “disponível na Fase 4/5”.
- `/mercado` **Market Dashboard**: Brasil / Internacional / Commodities, cada
  indicador com gráfico histórico e seletor de janela.
- `/status-dos-dados` — tabela de `/data/status`.
- `/metodologia` — render de `docs/01-metodologia.md`.

## Critérios de aceite
- Dashboard e Mercado com dados reais, fonte e timestamp em **todo** número.
- Botão Atualizar funciona e reflete novo timestamp.
- 5 estados (loading / success / empty / error / stale) implementados.
- Internacional/commodities: some ou mostra *stale* quando indisponível — nunca quebra.
- Testes de backend novos passando; smoke test de frontend (Playwright) do Dashboard.
- `ruff` limpo no backend; `tsc` + `eslint` limpos no frontend.

## Ordem de execução
1.1 → 1.2 → 1.4 → 1.5 → 1.3 → (checkpoint backend) → 1.6 → 1.7 → 1.8
