# Fase 2 — Empresas & Análise Fundamentalista (plano)

**Branch:** `fase-2-empresas-fundamentos` (a partir de `fase-1-dashboard-mercado`)
**Objetivo:** o usuário pesquisa, filtra, analisa e compara empresas — fundamentos,
valuation e histórico — com fonte e "Como foi calculado?" em tudo.

## Risco central
A normalização das demonstrações da CVM é o maior risco do MVP (planos de conta
variam por empresa/setor; ITR é acumulado no ano). **Mitigação:** começar pelo
Fundamentus (indicadores já calculados, cobre o universo no dia 1), construir o
parser da CVM **em paralelo** para a Camada 1 (~40–50 não-financeiras),
validando um contra o outro.

## Backend

### 2.1 `BrapiProvider` (fallback de preço)
`MarketDataProvider` secundário. Resolve as ~14 ações que o Yahoo não retorna
(EMBR3, ELET3/6, JBSS3, BRFS3, CPLE6, CCRO3, NTCO3…). `refresh_prices` já tem
retry individual — passa a tentar o brapi quando o Yahoo falha. Free tier:
verificar necessidade de token; degradar com elegância se indisponível.

### 2.2 `FundamentusProvider` (indicadores prontos — bootstrap/cross-check/FII)
`FundamentalDataProvider`, `provides_computed_indicators = True`.
- `resultado.php` → uma requisição, tabela com P/L, P/VP, PSR, P/EBIT, EV/EBIT,
  EV/EBITDA, Mrg Bruta/EBIT/Líq, ROIC, ROE, Dív.Líq/Patrim, Div.Yield,
  Cresc.Rec.5a, Liq.2meses, Patrim.Líq — de todas as ações.
- `detalhes.php?papel=XXXX` → LPA, VPA, dívida bruta/líquida, receita e lucro
  12m/3m, nº de ações, setor/subsetor.
- `fii_resultado.php` → P/VP, DY, FFO yield, liquidez dos FIIs.
- Parsing: BeautifulSoup + números pt-BR ("1.234,56", "12,3%"). Cache 1×/dia.
- Exibição: "Fonte: Fundamentus · DD/MM · metodologia da fonte".

### 2.3 `CVMProvider` (dados oficiais — Camada 1)
Downloads de `dados.cvm.gov.br` para `data/raw/cvm/` (cache em disco):
- Cadastro: `CIA_ABERTA/CAD/DADOS/cad_cia_aberta.csv`
- DFP (anual): `CIA_ABERTA/DOC/DFP/DADOS/dfp_cia_aberta_{ano}.zip` (BPA, BPP, DRE, DFC, DVA)
- ITR (trimestral): `CIA_ABERTA/DOC/ITR/DADOS/itr_cia_aberta_{ano}.zip`
Colunas-chave: `CD_CVM`, `CD_CONTA`, `DS_CONTA`, `VL_CONTA`, `DT_FIM_EXERC`,
`ORDEM_EXERC` (ÚLTIMO/PENÚLTIMO), `ESCALA_MOEDA`, `GRUPO_DFP`.

### 2.4 `FundamentalDataEngine`
1. **Mapa de contas** CVM → linhas canônicas (padrão DRE não-financeira):
   `3.01` Receita · `3.02` Custo · `3.03` Lucro Bruto · `3.05` EBIT (result. antes
   do financeiro) · `3.06` Result. Financeiro · `3.07` LAIR · `3.08` IR/CS ·
   `3.11` Lucro Líquido. BP: `1` Ativo Total · `1.01.01` Caixa · `2.03` PL ·
   empréstimos (circ. + não circ.) + debêntures. D&A: da DFC (método indireto).
2. **De-cumular ITR:** T2 = 1S − T1 · T3 = 9M − 1S · T4 = FY(DFP) − 9M.
3. Tratar consolidado vs individual, reapresentações, escala da moeda.
4. Persistir: `financial_statements`, `financial_statement_lines`,
   `fundamental_periods` (discretos), TTM.

### 2.5 Indicadores fundamentalistas (cálculo interno)
ROE, ROIC, ROA, margens (bruta/EBIT/EBITDA/líquida), crescimento receita/EBITDA/
lucro (YoY + CAGR 3a), dívida bruta/líquida, DL/EBITDA, cobertura de juros —
fórmulas em `docs/01-metodologia.md`. `confidence` por indicador.
**Cross-check** contra Fundamentus → `data_quality_issue` se divergir > limiar.

### 2.6 Valuation
`market_cap` = preço × ações (CVM/Fundamentus). EV, P/L, P/VP, EV/EBITDA,
EV/EBIT, DY. Série histórica de múltiplos (aproximação: TTM mais recente por
período de preço). Contexto: min/média/mediana/máx da própria série.

### 2.7 Fundamental Score (0–100)
4 pilares (Rentabilidade 30 · Crescimento 25 · Endividamento 25 · Consistência
20), cada métrica normalizada por percentil (winsor. p5–p95). `components_json`
para o "Como foi calculado?". Não usa valuation.

### 2.8 Endpoints
- `GET /assets` — novas colunas: P/L, P/VP, EV/EBITDA, DY, ROE, ROIC, fundamental_score
- `GET /assets/{ticker}/overview` — snapshot + métricas-chave
- `GET /assets/{ticker}/fundamentals` — rentabilidade/crescimento/endividamento + histórico
- `GET /assets/{ticker}/valuation` — múltiplos + faixa histórica
- `GET /assets/{ticker}/statements` — DRE/BP resumidos (anual + trimestral)
- `GET /assets/{ticker}/score` — Fundamental Score detalhado
- `GET /screener` — combinar critérios numéricos (ROE >, P/L <, DL/EBITDA <, DY >)
- `GET /compare?a=PETR4&b=VALE3` — comparador

## Frontend
- **Empresas** (`/empresas`) — Stock Explorer: tabela densa (ticker, empresa,
  setor, preço, var%, market cap, P/L, P/VP, EV/EBITDA, DY, ROE, ROIC,
  Fundamental Score), ordenação, busca, filtros (setor, valuation, qualidade,
  crescimento), favoritar. "—" quando indisponível.
- **Screener** (`/screener`) — construtor de regras (métrica · operador · valor),
  contagem em tempo real, resultados.
- **Página da Empresa** (`/empresas/[ticker]`) — Header (ticker, nome, setor,
  preço, var, market cap, mín/máx 52s), Company Snapshot (Saúde/Crescimento/
  Endividamento, cada um com drawer "Como foi calculado?"), tabs: Visão Geral,
  Fundamentos (gráficos históricos), Valuation (múltiplo atual vs. faixa), Técnico
  (reaproveita a lógica; gráfico de preço + SMA/RSI/MACD — engine técnico entra aqui).
- **Comparador** (`/comparador`) — 2 empresas lado a lado + coluna de diferença.

## Ordem de execução
2.1 → 2.2 → (Empresas + Screener + Comparador no frontend sobre Fundamentus) →
2.3 → 2.4 → 2.5 → 2.6 → 2.7 → (Página da Empresa completa) → cross-check.

## Critérios de aceite
- ≥ 40 empresas Camada 1 com ROE/ROIC/margens/dívida calculados da CVM + histórico
- Todo indicador e score respondem "Como foi calculado?" (componentes + dados + fonte)
- Fundamentus rotulado como fonte da fonte; cálculo próprio marcado como interno
- Screener e Comparador funcionais com dados reais
- `ruff` + `pytest` limpos no backend; `tsc` + `eslint` + `build` limpos no frontend
- Ativo sem dado: "DADO NÃO DISPONÍVEL", nunca estimado
