# Metodologia dos Cálculos — Fonte Única de Verdade

Este documento é a referência dos textos exibidos em "Como foi calculado?".
Engines e UI devem ler daqui — nada de fórmula divergente entre doc e código.
Toda métrica derivada carrega `methodology_version` (abaixo) e `computed_at`.

**methodology_version atual:** `2026.1`

Convenções: preços = *Adjusted Close* (ajustado por proventos e desdobramentos);
ano com 252 pregões; retornos diários simples salvo indicação; janelas padrão
entre parênteses.

---

## 1. Retorno

- Retorno diário: `r_t = P_t / P_{t-1} − 1`
- Retorno acumulado do período: `Π(1 + r_t) − 1`
- Retorno anualizado de uma série: `(V_final / V_inicial)^(252 / n_pregões) − 1`

## 2. Carteira (MVP)

- Valor em `t`: `Σ_i (quantidade_i × P_{i,t})`
- Retorno do dia: `V_t / V_{t-1} − 1` — **ignora aportes/retiradas intradiários**
  (limitação documentada; TWR com fluxo de caixa fica para V1.1)
- Resultado da posição: `quantidade × (P_atual − preço_médio)`
- Rentabilidade da posição: `P_atual / preço_médio − 1`
- Peso do ativo: `valor_posição_i / V_total`
- Contribuição para o retorno: `peso_{i,t-1} × r_{i,t}`

## 3. Benchmarks

- **IBOV:** mesmo cálculo de retorno sobre o nível do índice.
- **CDI:** acúmulo geométrico da série diária do BACEN (fator ao dia):
  `Π(1 + cdi_dia) − 1`.

## 4. Volatilidade

- `σ_diária` = desvio-padrão amostral de `r_t` na janela (252)
- Anualizada: `σ_diária × √252`
- Da carteira: `σ_p = √(wᵀ Σ w)`, `Σ` = matriz de covariância dos retornos
  diários dos ativos na janela; `w` = pesos atuais.

## 5. Sharpe Ratio (ex-post)

`Sharpe = (R_p_ann − R_f_ann) / σ_p_ann`

- `R_f`: taxa livre de risco configurável (padrão: Selic over acumulada e
  anualizada na janela; alternativa: CDI).
- Sempre exibir: janela, taxa usada, benchmark.

## 6. Drawdown

- `peak_t = max(V_0..V_t)`
- `dd_t = V_t / peak_t − 1`
- **Max Drawdown** = `min(dd_t)`; registra data do pico, data do vale e tempo de
  recuperação (pregões até `V` retornar ao `peak`; ou "não recuperado").
- Gráfico *underwater* = série `dd_t`.

## 7. Correlação

- Pearson sobre retornos diários na janela (252):
  `ρ_ij = cov(r_i, r_j) / (σ_i σ_j)`
- Exige sobreposição mínima de 63 pontos; caso contrário, célula = "—".

## 8. Concentração

- Top-N %: soma dos N maiores pesos.
- HHI: `Σ w_i²` (0–1).
- Alertas (limites padrão, configuráveis): top-3 > 40% **ou** HHI > 0,18.
- Por setor: agrega pesos pelo `segment` da empresa.

## 9. Diversification Indicator (0–100)

Média ponderada de 4 componentes normalizados:

| Componente | Peso | Normalização |
|---|---|---|
| Nº de ativos | 25 | satura em ~15–20 |
| 1 − HHI | 30 | direto |
| Nº de setores | 20 | satura em ~8 |
| 1 − correlação média dos pares | 25 | direto |

## 10. Beta

`β_i = cov(r_i, r_mkt) / var(r_mkt)` — retornos diários, janela 252, `r_mkt` = IBOV.

## 11. Indicadores fundamentalistas

TTM = soma dos 4 últimos trimestres discretos (ITR de-cumulado); usa anual quando
TTM indisponível. Marca `confidence` quando há aproximação.

| Indicador | Fórmula |
|---|---|
| ROE | Lucro Líquido TTM / Patrimônio Líquido médio |
| ROA | Lucro Líquido TTM / Ativo Total médio |
| ROIC | NOPAT / Capital Investido; NOPAT = EBIT × (1 − alíquota efetiva); Capital Investido = Dívida Bruta + PL − Caixa |
| Alíquota efetiva | Imposto / LAIR, limitada a [0; 34%] |
| Margem Bruta | Lucro Bruto / Receita Líquida |
| Margem EBIT | EBIT / Receita Líquida |
| Margem EBITDA | (EBIT + D&A) / Receita Líquida |
| Margem Líquida | Lucro Líquido / Receita Líquida |
| Crescimento YoY | X_t / X_{t−4T} − 1 (ou anual: X_ano / X_ano−1 − 1) |
| CAGR (n anos) | (X_t / X_{t−n})^(1/n) − 1 — só se ambos > 0 |
| Dívida Bruta | Empréstimos e financiamentos (circ. + não circ.) + debêntures/arrendamentos quando classificados |
| Dívida Líquida | Dívida Bruta − Caixa e equivalentes − aplicações financeiras de curto prazo |
| Dívida Líquida / EBITDA | Dívida Líquida / EBITDA TTM |
| Cobertura de Juros | EBIT TTM / Despesa Financeira (juros) TTM |

## 12. Múltiplos de valuation

| Múltiplo | Fórmula |
|---|---|
| P/L | Market Cap / Lucro Líquido TTM |
| P/VP | Market Cap / Patrimônio Líquido |
| EV | Market Cap + Dívida Bruta − Caixa (+ minoritários quando disponível) |
| EV/EBITDA | EV / EBITDA TTM |
| EV/EBIT | EV / EBIT TTM |
| Dividend Yield | Proventos por ação (12m) / Preço |
| Market Cap | Preço × ações em circulação (ações da CVM; fallback Yahoo) |

**Contexto de valuation:** comparar o valor atual com min / média / mediana / max
da própria série histórica (janela ≥ 3–5 anos). Linguagem: *"o múltiplo atual está
X% abaixo da média de 5 anos"* — **nunca** "está barato".

## 13. Indicadores técnicos (sobre Adj Close diário)

| Indicador | Definição |
|---|---|
| SMA(n) | média simples dos últimos n fechamentos |
| EMA(n) | EMA_t = α·P_t + (1−α)·EMA_{t−1}, α = 2/(n+1); seed = SMA(n) |
| RSI(14) | 100 − 100/(1+RS), RS = média de ganhos / média de perdas (suavização de Wilder) |
| MACD | EMA(12) − EMA(26); sinal = EMA(9) do MACD; histograma = MACD − sinal |
| Bollinger(20, 2) | SMA(20) ± 2·σ(20) |

**Regra de tendência (Technical Dashboard):**
- Alta: `close > SMA20 > SMA50 > SMA200` e SMA50 com inclinação positiva
- Baixa: espelho da regra de alta
- Lateral: caso contrário

## 14. Fundamental Score (0–100)

Quatro pilares; cada métrica normalizada por percentil no universo (winsorizada
p5–p95) → 0–100. Score = média ponderada dos pilares **com dado disponível**
(repesa quando falta). **Não usa valuation.**

| Pilar | Peso | Métricas |
|---|---|---|
| Rentabilidade | 30 | ROE, ROIC, Margem EBITDA (vs. setor) |
| Crescimento | 25 | CAGR de Receita e de Lucro (3 anos) |
| Endividamento | 25 | Dívida Líquida/EBITDA, Cobertura de Juros (invertidos) |
| Consistência | 20 | anos com lucro, estabilidade de margens, variância do ROE |

`components_json` guarda, por item: valor bruto, percentil, peso.

## 15. Risk Score

- **Ativo:** volatilidade 12m (percentil), beta vs. IBOV, Dívida Líquida/EBITDA da
  empresa, max drawdown 3 anos. Maior = mais arriscado.
- **Carteira:** `σ_p` anualizada, max drawdown histórico, concentração (HHI/top-3),
  endividamento médio ponderado das empresas.

Normalizado e ponderado; drawer "Como foi calculado?" mostra todos os componentes.

---

## 16. Carteira Quantitativa Ótima

Modelo quantitativo (não recomendação). Combina o filtro fundamentalista com uma
otimização de média-variância de máxima razão de Sharpe.

1. **Pool de candidatas.** Ações/units ativas com **liquidez** suficiente (volume
   financeiro médio diário ≥ R$ 3 mi nos últimos ~60 pregões, pela mediana) que
   passam num filtro de qualidade (lucro líquido 12m > 0, margem líquida > 0,
   ROE > 0, Dívida Líquida/EBITDA ≤ 4) e possuem Fundamental Score. Ordenadas pelo
   score, ficam as 40 melhores.
2. **Covariância (risco).** `Σ = cov(retornos diários) · 252`, com encolhimento
   de 15% para a diagonal: `Σ* = 0,85·Σ + 0,15·diag(Σ)`.
3. **Retorno esperado (μ).** Excesso sobre o CDI:
   `μ_i − rf = 0,40·(m_i − rf) + 0,60·tilt_i`, onde `m_i` é a média histórica
   anualizada encolhida 60% para a média transversal do grupo, e
   `tilt_i = (percentil_do_score_i − 0,5)·0,10` (limites ±5% a.a.).
   `rf` = CDI anualizado (média dos últimos 252 fatores diários). É uma
   **estimativa**, não uma previsão.
4. **Seleção e otimização.** Uma 1ª otimização (sem piso) ranqueia o pool; ficam
   os N maiores, N = alvo (10–15). A carteira final resolve
   `max (wᵀμ − rf)/√(wᵀΣw)` sujeito a `Σw = 1`, `0,03 ≤ w_i ≤ 0,15`,
   `Σ_{i∈setor} w_i ≤ 0,30` (SLSQP, múltiplos pontos de partida). O **piso de 3%**
   garante a diversificação mínima e evita a concentração típica do máx. Sharpe
   puro. Se `0,03·N > 1` o piso é relaxado para `0,9/N`.
5. **Contribuição ao risco.** `RC_i = w_i·(Σw)_i`, normalizada para somar 100%.
6. **Comparações.** Mesmos ativos com pesos iguais e com mínima variância.
7. **Fronteira eficiente.** Para uma grade de retornos-alvo, minimiza `wᵀΣw` com
   `wᵀμ = alvo`.

### 16.1 Histórico da carteira (snapshots)

- **Registro imutável.** Cada registro guarda data-base (último pregão usado), parâmetros
  (nº-alvo de ativos, janela), versão da metodologia, métricas esperadas, pesos e o resultado
  completo. Append-only: sem edição nem remoção. Um registro idêntico (mesma data, parâmetros e
  pesos — impressão digital SHA-256) não é duplicado.
- **Quando registra.** Manualmente ("Registrar no histórico") e automaticamente ao fim de cada
  atualização de dados (`refresh_all`, `atualizar-tudo`, scheduler), com os parâmetros padrão
  (12 ativos, 504 pregões).
- **Desempenho "desde então" (hipotético).** Compra e segura com os pesos do registro, do último
  preço ajustado em/antes da data-base até o último preço disponível:
  `R = Σ wᵢ·(Pᵢ,fim/Pᵢ,início − 1) / Σ wᵢ` (renormaliza pelos ativos com preço novo; `coverage`
  informa a fração coberta). Comparado a IBOV (variação do índice) e CDI (produto dos fatores
  diários no período). Sem rebalanceamento, custos ou impostos — não é rentabilidade realizada.
- **Comparação A→B.** Entraram/saíram/mudaram de peso e giro `½·Σ|w_B − w_A|`. Aviso quando as
  versões de metodologia diferem.
- **Sem retroativo.** Não se reconstroem datas passadas: os fundamentos não são "point-in-time"
  (usar os de hoje no passado seria viés de antecipação). O histórico começa no 1º registro.

Custos, impostos, liquidez e rebalanceamento não são modelados. Erros de
estimativa de μ e Σ podem ser grandes; desempenho passado não garante futuro.

## 17. Comparação de carteiras do usuário

Não cria fórmulas novas: reaproveita Carteira (§2), Risco (§4–10, §15) e Benchmarks (§3) e
acrescenta o **alinhamento** para a comparação ser justa.

- **Risco** (`compute_risk`): volatilidade, retorno anualizado, Sharpe (vs CDI), beta (vs IBOV),
  drawdown, concentração (top-3, HHI), setores, correlação média, Diversificação e Risk Score —
  todos com os **pesos atuais** de cada carteira, na janela pedida (63/126/252/504 pregões).
  Cada carteira usa o maior trecho em comum dos seus próprios ativos; `window_days` e `as_of`
  voltam por carteira e há aviso quando a diferença é material (> 5% da janela).
- **Desempenho**: séries hipotéticas (§2) restritas às **datas que todas as carteiras têm** e
  rebaseadas para 100 numa **data inicial comum**; o retorno do período é último/primeiro − 1
  sobre essa série. IBOV e CDI no mesmo recorte.
- **Sobreposição** entre A e B = `Σ min(w_A,i ; w_B,i)` (% do patrimônio em ativos comuns, 0–100).
- **Correlação entre carteiras**: correlação dos retornos diários das séries alinhadas
  (mín. 20 pontos).
- **Destaque do "melhor"** só onde faz sentido: maior é melhor (retorno, Sharpe, drawdown mais
  próximo de 0, nº de setores, Diversificação); menor é melhor (volatilidade, top-3, HHI,
  correlação média, Risk Score). Beta, valor e nº de ativos são neutros.
- **Limitações**: não é rentabilidade realizada (ignora aportes, retiradas, custos e impostos) e
  carteiras montadas a partir do próprio histórico (ex.: a Quantitativa) têm **viés de amostra**.

---

## Registro de mudanças de metodologia

| Versão | Data | Mudança |
|---|---|---|
| 2026.1 | 2026-09-08 | Versão inicial. |
| 2026.1 | 2026-09-08 | §16 Carteira Quantitativa Ótima (média-variância + filtro fundamentalista). |
| 2026.1 | 2026-10-29 | §16.1 histórico de snapshots; §17 comparação de carteiras (sem mudança de fórmula). |
