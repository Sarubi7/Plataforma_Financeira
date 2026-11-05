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
- **Quando registra.** Manualmente ("Registrar no histórico") com os parâmetros escolhidos na tela,
  e automaticamente a cada sincronização da carteira-referência (§16.2): fim de atualização de dados
  (`refresh_all`, `atualizar-tudo`, scheduler) e a cada abertura da plataforma (12 ativos, janela
  adaptativa — ver §16.2).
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

### 16.2 Carteira-referência (benchmark padrão)

A Carteira Quantitativa Ótima também é mantida como uma `Portfolio` de verdade
(`is_model_benchmark = true`), sempre rebalanceada para os pesos mais recentes — serve de base
padrão de comparação em "Comparar Carteiras", sem precisar "aplicar" o modelo manualmente.

- **Janela adaptativa.** Pede o máximo (1260 pregões ≈ 5 anos); o engine usa o quanto de histórico
  em comum realmente existir entre os ativos escolhidos (`lookback_days` no resultado reflete o
  valor realizado, não o pedido). **Piso de 504 pregões (~2 anos):** se o histórico disponível ficar
  abaixo disso, a sincronização não rebalanceia (mantém a carteira-referência como estava) — nunca
  materializa um modelo com menos de ~2 anos de dados.
- **Quando sincroniza.** `POST /model-portfolios/optimal/sync-benchmark` — chamado pelo frontend a
  cada abertura da Dashboard — e ao fim de cada atualização de dados. Idempotente: recalcular com o
  mesmo preço do dia reescreve os mesmos valores sem efeito colateral.
- **Como rebalanceia.** Nocional fixo de R$ 100.000, dividido pelos pesos-alvo do modelo
  (`qtd = 100000 × peso% / preço`, em frações — não arredonda para lotes). O preço médio de cada
  posição é reescrito para o preço do dia a cada rebalanceio: o "resultado sobre custo" dessa
  carteira reflete apenas o período desde o último rebalanceio, não desde a criação. O "retorno no
  período" em "Comparar Carteiras" (hipotético, pesos atuais aplicados ao passado) não é afetado —
  é recalculado a partir das quantidades de hoje, como para qualquer outra carteira (§2).
- **Fica de fora.** Exclusão manual é permitida (qualquer carteira pode ser excluída); a
  carteira-referência é recriada na próxima sincronização.

### 16.3 Carteiras de consultores (importadas de agregadores)

Carteiras recomendadas por corretoras/casas de análise (XP, BTG, Itaú, Bradesco, Genial etc.),
importadas de matérias públicas de agregadores (Mais Retorno, Suno Notícias) — **não** é dado
oficial nem estruturado: é extração de texto best-effort, sempre revisada pelo usuário antes de
salvar. Ver `app/ingestion/external_portfolios.py`.

- **Extração.** Busca a página (`httpx`), quebra em parágrafos (`BeautifulSoup`) e procura, em cada
  parágrafo, nomes de casas conhecidas (`KNOWN_HOUSES`) e tickers explícitos da B3
  (regex `[A-Z]{4}\d{1,2}`, validados contra o nosso universo). Se exatamente UMA casa aparece no
  parágrafo, todo ticker ali é atribuído a ela; parágrafos sem casa ou com casa ambígua são
  ignorados — por design, para não "advinhar" atribuição errada.
- **Nunca salva direto.** `POST /external-portfolios/preview` só extrai e devolve para revisão (a
  tela permite remover/adicionar ticker por casa antes de confirmar). `POST /external-portfolios/import`
  salva só o que foi confirmado.
- **Materialização.** Cada casa confirmada (mínimo 3 ativos) vira uma `Portfolio` real
  (`is_external_reference = true`, nocional R$ 100.000, peso igual entre os ativos). O preço médio
  usa o fechamento do 1º pregão em/após o mês de referência informado (aproximação do "preço na
  época da recomendação"); sem isso, cai para o preço mais recente. Idempotente por
  (casa, mês de referência): reimportar atualiza a mesma carteira.
- **Limitação central.** Empresa citada sem o ticker explícito no texto (comum em prosa) **não** é
  capturada — e trocas "saiu X, entrou Y" no mesmo parágrafo às vezes ficam misturadas (ambos os
  tickers entram na lista para revisão manual remover o que saiu). Ver docs/known-issues.md.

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

## 18. Valor Justo e Margem de Segurança

Motor de Valuation (`app/engines/valuation.py`) — calcula o valor justo por ação
e a margem de segurança de cada ação/unit. **Não se aplica a FII/ETF/BDR**
(sem demonstrações comparáveis). Snapshot diário em `company_valuations`
(append-only), recalculado por `refresh-valuation`.

| Método | Fórmula | Quando não é calculado |
|---|---|---|
| Graham Number | `√(22,5 × LPA × VPA)` | LPA ou VPA ≤ 0; empresas financeiras |
| Owner Earnings (proxy) | Fluxo de Caixa Livre reportado (Yahoo Finance, não-oficial) | FCF indisponível na fonte |
| Owner Earnings Yield | Owner Earnings / Valor de Mercado | idem |
| Custo de equity (Ke) | CAPM: Selic (meta, BACEN) + β × 5,5% (prêmio de risco, premissa) | Selic ou β indisponíveis |
| WACC | Ke × peso do equity + Kd×(1−IR) × peso da dívida; Kd ≈ Selic + 3 p.p. | Ke indisponível |
| DCF (3 cenários) | FCF projetado 5 anos (g editável por cenário) + valor terminal (Gordon, g_perp = 3% a.a.) descontados a WACC; menos dívida líquida, ÷ ações | WACC ≤ g_perp; FCF ≤ 0; empresas financeiras |
| Reverse DCF | Busca binária do `g` tal que DCF(g) = preço atual | preço fora de [DCF(−30%), DCF(+50%)] |
| Múltiplos setoriais | `LPA × P/L mediano do setor`; `VPA × P/VP mediano`; `(EBITDA × EV/EBITDA mediano − Dívida Líquida) / ações` | setor com < 3 comparáveis |
| Valor justo consolidado | Financeiras: só P/VP setorial. Demais: média simples de Graham, DCF (cenário base) e múltiplos disponíveis | nenhum método disponível |
| Margem de Segurança | `(Valor Justo − Preço) / Valor Justo` | valor justo indisponível |

**Categorias de margem de segurança:** > 40% desconto elevado · 30–40% muito
atrativo · 20–30% interessante · 10–20% moderado · 0–10% próximo do valor justo
· < 0% acima do valor justo.

**Limitações explícitas** (nunca omitir — ver §20 do briefing do produto):
- LPA/VPA vêm do cálculo próprio (CVM) quando disponíveis; hoje o
  `FundamentalDataEngine` não deriva esses dois campos por ação, então cai para
  o Yahoo Finance (`trailingEps`/`bookValue`, não-oficial) — sinalizado em
  `notes` da resposta.
- "Múltiplo setorial" compara com a **mediana cross-section do setor**, não com
  a série histórica própria da empresa (não há preço casado por data o
  suficiente para isso ainda) — ver docs/known-issues.md.
- Sem normalização de ciclo para commodities/cíclicas: lucro de topo/fundo de
  ciclo distorce P/L, Graham e DCF dessas empresas.
- WACC simplificado (CAPM de 1 fator; sem ajuste por estrutura-alvo de capital
  ou risco-país explícito além da Selic).
- Owner Earnings é uma aproximação via FCF total reportado — não distingue
  capex de manutenção de capex de expansão.
- DCF/Graham não se aplicam a bancos e seguradoras (`Company.is_financial`).

## 19. Consenso de Mercado (preço-alvo e recomendações de analistas)

Fonte: Yahoo Finance (não-oficial) — preço-alvo e recomendações **agregados** de
diversos analistas que cobrem o ativo. Não há, nesta fonte, os valores
individuais de cada analista nem a instituição responsável por cada
recomendação — só os agregados abaixo. Ver `app/engines/consensus.py`.

| Indicador | Fórmula/fonte | Quando falta |
|---|---|---|
| Preço-alvo médio/mediano/máx./mín. | `targetMeanPrice`/`targetMedianPrice`/`targetHighPrice`/`targetLowPrice` (Yahoo) | sem cobertura de analistas |
| Nº de analistas | `numberOfAnalystOpinions` (Yahoo) | idem |
| Desconto/prêmio | `(alvo / preço − 1) × 100`, calculado para média, mediana, máx. e mín. — positivo = abaixo do alvo | alvo indisponível |
| Recomendação (rótulo) | `recommendationMean` (escala Yahoo 1=compra forte…5=venda forte) mapeado em 5 faixas | recomendação indisponível |
| Distribuição de recomendações | `Ticker.recommendations` — contagem compra-forte/compra/neutro/venda/venda-forte por período (mês atual e 3 anteriores) | sem dado de distribuição |
| Amplitude relativa | `(alvo_máx − alvo_mín) / alvo_médio` — **proxy de dispersão, NÃO é desvio-padrão real** (exigiria a amostra completa de cada analista, indisponível nesta fonte) | — |
| Confiabilidade | Heurística: < 3 analistas → insuficiente; ≥ 10 analistas + amplitude ≤ 80% + divergência média/mediana ≤ 15% → alta; ≥ 6 + amplitude ≤ 80% → moderada; demais com ≥ 3 → baixa | — |

**Bandas de desconto/prêmio** (configuráveis, `DISCOUNT_BANDS`): > 40% desconto
extremo · 25–40% desconto relevante · 10–25% desconto moderado · −10 a 10%
próximo do preço justo · −25 a −10% prêmio moderado · < −25% prêmio elevado.

**Snapshot diário.** `analyst_consensus` (append-only, uma linha por ativo/dia),
recalculado via `python -m scripts.manage refresh-consensus`, incluso em
`atualizar-tudo` e no job semanal do scheduler.

**Limitações explícitas:**
- **Sem desvio-padrão/percentis reais** — o Yahoo só expõe os agregados
  (média/mediana/máx./mín./contagem), não a amostra individual. A "amplitude
  relativa" é um proxy transparente, documentado como tal em toda resposta da
  API (nunca apresentado como estatística formal).
- **Sem instituição responsável** — `Ticker.upgrades_downgrades` (que traria a
  casa por trás de cada nota) está vazio para todos os tickers B3 testados; a
  atribuição por analista/instituição individual não é possível com esta fonte.
- **Sem histórico de revisão do preço-alvo** — só a tendência de contagem de
  recomendações (4 meses) é exposta pelo Yahoo; a evolução do valor do alvo em
  si só passa a existir a partir do nosso próprio snapshot diário (sem
  retroativo, mesmo princípio do §16.1).
- Ranking de maior desconto, sozinho, favorece empresas pequenas/ilíquidas com
  poucos analistas — por isso o ranking expõe confiabilidade e Fundamental
  Score lado a lado (mesma lógica do ranking de valuation, §18).

## 20. Matriz de Oportunidades (convergência entre módulos)

Cruza três sinais independentes por ativo — **nenhum cálculo novo**, só
combinação do que §14, §18 e §19 já produzem, mais a presença nas carteiras
monitoradas (a sua, a Quantitativa Ótima e as importadas de consultores, §16-17).
Ver `app/engines/opportunities.py`.

- **Melhor desconto disponível.** `max(margem_de_segurança_%, desconto_vs_alvo_mediano_%)`
  — os dois vêm de bases diferentes (valor justo calculado vs. preço-alvo de
  mercado) e nunca são somados/misturados num número só; a matriz expõe os
  dois separadamente e só usa o maior como gatilho de classificação. Usa o
  alvo **mediano** dos analistas (não a média, §19) porque é mais robusto a um
  único analista com alvo fora da curva — com poucos analistas cobrindo o
  papel (comum na B3), esse outlier pesa demais na média.
- **Presença em carteiras.** Para cada `Portfolio` com posições, calcula o peso
  de cada ativo (`compute_summary`, §2) e marca a origem: `minha_carteira`
  (qualquer carteira do usuário), `modelo` (`is_model_benchmark`, §16.2) ou
  `consultor` (`is_external_reference`, §16.3).
- **Classificação** (regras de corte, não modelo preditivo):
  - **Oportunidade** — melhor desconto ≥ 20% **e** Fundamental Score ≥ 60.
  - **Avaliar preço** — melhor desconto ≤ −10% (acima do valor/alvo) **e**
    presente em ≥ 2 carteiras monitoradas (muito recomendado, mas caro).
  - **Monitorar** — desconto relevante sem fundamentos confirmados, ou
    desconto pequeno.
  - **Sem sinal** — nenhum dos três pilares calculado para o ativo.
- **Por quê isso importa.** Replica, de propósito, a mesma defesa já usada no
  ranking de valuation (§18) e no de consenso (§19): desconto alto sozinho
  favorece empresas pequenas/distressed — o piso de Fundamental Score (60)
  filtra isso automaticamente na classificação "Oportunidade".

---

## Registro de mudanças de metodologia

| Versão | Data | Mudança |
|---|---|---|
| 2026.1 | 2026-09-08 | Versão inicial. |
| 2026.1 | 2026-09-08 | §16 Carteira Quantitativa Ótima (média-variância + filtro fundamentalista). |
| 2026.1 | 2026-10-29 | §16.1 histórico de snapshots; §17 comparação de carteiras (sem mudança de fórmula). |
| 2026.1 | 2026-11-03 | §18 Valor Justo e Margem de Segurança (Graham, Owner Earnings, DCF, Reverse DCF, múltiplos setoriais). |
| 2026.1 | 2026-11-03 | §16.2 Carteira-referência (benchmark padrão, janela adaptativa até 5 anos, sem mudança de fórmula). |
| 2026.1 | 2026-11-03 | §16.3 Carteiras de consultores (importação de agregadores, sem fórmula nova — materializa como Portfolio real). |
| 2026.1 | 2026-11-04 | §19 Consenso de Mercado (preço-alvo e recomendações de analistas, Yahoo Finance). |
| 2026.1 | 2026-11-04 | §20 Matriz de Oportunidades: "desconto de consenso" passa a usar o alvo mediano em vez do médio (mais robusto a outliers com poucos analistas). |
| 2026.1 | 2026-11-04 | §20 Matriz de Oportunidades (cruza §14+§18+§19+carteiras monitoradas; sem fórmula nova). |
