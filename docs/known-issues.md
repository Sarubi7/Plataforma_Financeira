# Limitações e problemas conhecidos

Registro honesto do que ainda não funciona ou funciona parcialmente. Alinhado ao
princípio de transparência (docs/00-visao-geral.md).

## Fontes de dados

| Item | Situação | Plano |
|---|---|---|
| **IFIX** (índice de FIIs) | Yahoo não tem série histórica utilizável (`^IFIX.SA` vazio, `IFIX.SA` com 1 ponto). Exibido como "DADO NÃO DISPONÍVEL". | Tentar B3 (dado público) ou brapi. |
| **~28 papéis não retornam do Yahoo** (AXIA6, CRFB3, AZUL4, GOLL4, STBP3, NTCO3; alguns FIIs de baixa liquidez; poucos BDRs) | Yahoo responde 404/"no data" para esses `.SA`, às vezes de forma intermitente. Marcados como PARTIAL, sem dado inventado. Aparecem no universo com "DADO NÃO DISPONÍVEL". | `BrapiProvider` (token gratuito) como fallback de preço. |
| **BDRs e ETFs sem fundamentos completos** | São empresas no exterior (BDR) ou fundos (ETF) — sem CVM, e o Fundamentus não cobre nenhum dos dois. `refresh-yahoo-fundamentals` (parte de `atualizar-tudo`) preenche só o Dividend Yield via Yahoo Finance (`trailingAnnualDividendYield`); P/L, ROE, Fundamental Score etc. continuam ausentes — a metodologia de score não se aplica a esses tipos. | Fonte de fundamentos completa em USD (ex.: SEC/StockAnalysis) — fora do escopo V1. |
| **Nome/setor de papéis recém-adicionados** | Chegam como o ticker até o job de fundamentos rodar `detalhes.php` (nome da empresa, setor, subsetor). O botão "Atualizar" só cobre preços; nome/setor vêm no job semanal ou em `refresh-fundamentals`. | Aceitável — enriquecimento é assíncrono e idempotente. |
| Preços internacionais / commodities | Best-effort via Yahoo. Podem faltar sem aviso; nunca derrubam a ingestão. | Aceitável para V1. |
| Outliers de preço em histórico antigo (pré-2012) | Splits e redenominação de moeda geram "saltos". Detecção de outlier agora só olha os últimos 120 dias. | Fase 2: capturar eventos corporativos (splits/bonificações) da CVM/Yahoo. |
| Market cap | Vem do Yahoo (`fast_info.market_cap`), atualizado por `refresh-asset-info` (lento, semanal). | Fase 2: ações em circulação da CVM (FRE/FCA) para cálculo próprio. |

## Valor Justo e Margem de Segurança (motor de Valuation)

| Item | Situação | Plano |
|---|---|---|
| LPA/VPA do cálculo próprio (CVM) | `FundamentalDataEngine` ainda não deriva LPA/VPA — Graham e múltiplos por ação caem para o Yahoo (`trailingEps`/`bookValue`, não-oficial). Sinalizado em `notes`. | Derivar LPA/VPA direto da CVM (lucro ÷ ações, patrimônio ÷ ações). |
| Múltiplo "histórico próprio" | Compara com a **mediana do setor** (cross-section), não com a série histórica da própria empresa — não há preço casado por data o suficiente ainda. | Casar `AssetPriceHistory` com `FundamentalPeriod` por data de referência. |
| Empresas cíclicas/commodities | Sem normalização de lucro de ciclo — P/L, Graham e DCF distorcem em topo/fundo de ciclo (ex.: VALE3, siderurgia). | Normalizar por médias de margem/ciclo (requer histórico mais longo). |
| WACC | CAPM de 1 fator simplificado (Selic + β × 5,5% fixo); sem estrutura-alvo de capital nem risco-país explícito. | Revisar prêmio de risco por fonte pública (ex.: Damodaran BR) quando houver uma gratuita e atualizada. |
| Owner Earnings | Proxy = FCF total reportado pelo Yahoo — não distingue capex de manutenção/expansão. | Avaliar breakdown de capex da CVM (DFC) quando o parser cobrir investimento. |
| DCF/Graham em bancos/seguradoras | Não calculados (metodologia não se aplica) — valor justo usa só P/VP setorial. | Modelo específico (ROE normalizado, custo de capital) — fora do escopo desta entrega. |
| **Ranking dominado por micro-caps/distressed** | Rodado para o universo (2026-11-03): o topo do `/valuation/ranking` sem filtro era quase todo penny stock ilíquida ou em dificuldade (ex.: AGXY3, em recuperação judicial, com 99,95% de "desconto"). Preço baixo + LPA/VPA/FCF minúsculos por ação geram múltiplos implícitos irreais nesses casos — não é erro de cálculo, é a metodologia não se aplicando bem a empresas nessa situação (ver §20 do briefing: "nunca tratar preço baixo como sinônimo de barato"). | Adicionado `fundamental_score` e `market_cap` ao ranking e filtros `min_market_cap`/`min_fundamental_score` — use-os. Falta telar automaticamente (ex.: exigir liquidez mínima por padrão). |

## Carteira-referência (benchmark padrão)

| Item | Situação | Plano |
|---|---|---|
| Custo médio resetado a cada rebalanceio | A carteira-referência reescreve o preço médio de cada posição para o preço do dia toda vez que sincroniza — "resultado sobre custo" dela reflete só o período desde o último rebalanceio, não desde a criação. "Retorno no período" (hipotético) em Comparar Carteiras não é afetado (usa as quantidades de hoje aplicadas ao passado, como qualquer carteira). | Aceitável para uma carteira-modelo; documentar bem na interface se gerar confusão. |
| Quantidades fracionárias | Ao contrário de "Aplicar este modelo" (lotes inteiros), a carteira-referência usa frações de ação para representar os pesos-alvo com exatidão. | Não é uma carteira executável — é só para comparação. |
| Viés de amostra na comparação | A Carteira Quantitativa tende a se sair bem no "retorno no período" porque foi otimizada sobre o próprio histórico usado na comparação — já avisado na tela de Comparar Carteiras. | Nenhum — é uma limitação de método, não um bug. |

## Consenso de Mercado (preço-alvo e recomendações de analistas)

| Item | Situação | Plano |
|---|---|---|
| Sem desvio-padrão/percentis reais | O Yahoo só expõe os agregados (média/mediana/máx./mín./contagem) — não a amostra individual de cada analista. Não calculamos desvio-padrão, coeficiente de variação ou percentis (P25/P75) porque seriam inventados sem a amostra. Usamos "amplitude relativa" `(máx−mín)/média` como proxy, sempre rotulado como tal, nunca como estatística formal. | Nenhum — limitação estrutural da fonte gratuita. Avaliar fonte paga (ex. Bloomberg, Refinitiv) só se justificar o custo. |
| Sem instituição responsável por recomendação | `Ticker.upgrades_downgrades` do yfinance (que traria a casa por trás de cada nota) está vazio para todos os tickers B3 testados (PETR4, VALE3, ITUB4, WEGE3, MGLU3) — parece não ser populado para ações brasileiras nesta fonte. | Nenhum por ora — sinalizado explicitamente na API/UI como "não identificável nesta fonte". |
| Sem histórico de revisão do preço-alvo | O Yahoo só dá a tendência de CONTAGEM de recomendações (4 meses), não a evolução do VALOR do alvo ao longo do tempo. | O histórico do valor do alvo passa a existir a partir de agora via nosso próprio snapshot diário (`analyst_consensus`) — sem retroativo. |
| Cobertura parcial do universo | Rodado para o universo inteiro (2026-11-04): 181 de 399 ativos com cobertura, 218 sem (`refresh-consensus`). Nem todo ativo tem `targetMeanPrice`/`numberOfAnalystOpinions` no Yahoo — small caps/baixa liquidez tendem a não ter cobertura de analistas. O ativo simplesmente não aparece no ranking, nunca com dado inventado. | Aceitável — reflete a cobertura real de analistas do mercado. |
| Cobertura só na classe de ação mais líquida | Dentro da mesma empresa, o Yahoo geralmente cobre só a classe mais líquida (ex.: ITUB4 tem consenso, ITUB3 não; SANB11 tem, SANB3/SANB4 não; TAEE11 tem, TAEE3/TAEE4 não) — não é uma falha pontual, é o padrão da fonte para quase toda ação com múltiplas classes na B3. | Aceitável — ao comparar/filtrar, prefira a classe mais líquida de cada empresa (já é a que normalmente tem mais volume e cobertura de qualquer forma). |

## Matriz de Oportunidades

| Item | Situação | Plano |
|---|---|---|
| Desconto de valuation e de consenso não são somados | São duas bases diferentes (valor justo calculado vs. preço-alvo de mercado) — a matriz usa o maior dos dois como sinal, nunca uma média ou soma, para não inventar um número que misture metodologias distintas. | Nenhum — é uma escolha de design documentada, não uma limitação a corrigir. |
| Classificação é regra de corte, não modelo | Os limiares (desconto ≥ 20%, Fundamental Score ≥ 60, ≥ 2 carteiras) são constantes fixas no código (`app/engines/opportunities.py`), não calibradas estatisticamente. | Considerar parâmetros configuráveis via API se o uso mostrar necessidade. |
| "Carteiras monitoradas" reflete só o que está na Plataforma Financeira | A contagem de presença em carteiras conta apenas as carteiras do usuário, a Quantitativa Ótima e as importadas de consultores — não é uma amostra de todas as carteiras do mercado. | Esperado — mesmo escopo de "Comparar Carteiras" (§17). |

## Carteiras de consultores (importação de agregadores)

| Item | Situação | Plano |
|---|---|---|
| Parser é best-effort, não dado oficial | Extrai tickers explícitos (regex) de parágrafos que citam uma casa conhecida, de matérias públicas (Mais Retorno, Suno). Empresa citada **sem** o ticker (comum em texto corrido, ex. "Nubank, Localiza, Equatorial") não é capturada — a carteira fica incompleta silenciosamente nesse caso. | Sempre revisar a pré-visualização antes de importar (a tela já força isso). Avaliar um fallback por nome de empresa (fuzzy match contra `Asset.name`) se a cobertura for insuficiente na prática. |
| Trocas "saiu X, entrou Y" no mesmo parágrafo | O parser não distingue a semântica — ambos os tickers (o que saiu e o que entrou) entram na lista para revisão; o usuário precisa remover manualmente o que não é mais a posição atual. | Nenhum por ora — mitigado pela revisão manual obrigatória antes de salvar. |
| Preço de referência pode faltar | Usa o fechamento do 1º pregão em até 10 dias após o mês de referência; se não houver (ativo muito recente, feriado prolongado), o ativo é descartado da importação (nunca estima um preço). | Aceitável — mesma política de "nunca inventar dados" do resto do projeto. |
| Fontes com paywall não são tentadas | O parser só lê o que `httpx` consegue buscar sem autenticação. Fontes pagas (ex. relatórios de assinatura) não funcionam — tentativa de busca só devolve o texto público da página (parede de paywall vira "sem carteira encontrada"), nunca credenciais são usadas. | Fora de escopo — o usuário usa fontes abertas (agregadores). |

## Produto

- **Retorno de carteira** é hipotético: mantém as posições atuais na janela e
  ignora aportes/retiradas — ver docs/01-metodologia.md §2. TWR com fluxo de
  caixa é incremento futuro.
- **Fundamental Score** só é calculado para ações/units com dados do Fundamentus
  ou CVM; FIIs, ETFs e BDRs ficam sem score (a metodologia não se aplica).
- **Carteira Quantitativa** considera apenas ações/units com histórico ≥ 200
  pregões e fundamentos — ver docs/01-metodologia.md §16.
