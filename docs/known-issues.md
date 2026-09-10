# Limitações e problemas conhecidos

Registro honesto do que ainda não funciona ou funciona parcialmente. Alinhado ao
princípio de transparência (docs/00-visao-geral.md).

## Fontes de dados

| Item | Situação | Plano |
|---|---|---|
| **IFIX** (índice de FIIs) | Yahoo não tem série histórica utilizável (`^IFIX.SA` vazio, `IFIX.SA` com 1 ponto). Exibido como "DADO NÃO DISPONÍVEL". | Tentar B3 (dado público) ou brapi. |
| **~28 papéis não retornam do Yahoo** (AXIA6, CRFB3, AZUL4, GOLL4, STBP3, NTCO3; alguns FIIs de baixa liquidez; poucos BDRs) | Yahoo responde 404/"no data" para esses `.SA`, às vezes de forma intermitente. Marcados como PARTIAL, sem dado inventado. Aparecem no universo com "DADO NÃO DISPONÍVEL". | `BrapiProvider` (token gratuito) como fallback de preço. |
| **BDRs sem fundamentos** | São empresas no exterior — sem CVM, e o Fundamentus não as cobre. Só preço/histórico/técnico. | Fonte gratuita de fundamentos em USD (ex.: SEC/StockAnalysis) — fora do escopo V1. |
| **Nome/setor de papéis recém-adicionados** | Chegam como o ticker até o job de fundamentos rodar `detalhes.php` (nome da empresa, setor, subsetor). O botão "Atualizar" só cobre preços; nome/setor vêm no job semanal ou em `refresh-fundamentals`. | Aceitável — enriquecimento é assíncrono e idempotente. |
| Preços internacionais / commodities | Best-effort via Yahoo. Podem faltar sem aviso; nunca derrubam a ingestão. | Aceitável para V1. |
| Outliers de preço em histórico antigo (pré-2012) | Splits e redenominação de moeda geram "saltos". Detecção de outlier agora só olha os últimos 120 dias. | Fase 2: capturar eventos corporativos (splits/bonificações) da CVM/Yahoo. |
| Market cap | Vem do Yahoo (`fast_info.market_cap`), atualizado por `refresh-asset-info` (lento, semanal). | Fase 2: ações em circulação da CVM (FRE/FCA) para cálculo próprio. |

## Produto

- **Retorno de carteira** é hipotético: mantém as posições atuais na janela e
  ignora aportes/retiradas — ver docs/01-metodologia.md §2. TWR com fluxo de
  caixa é incremento futuro.
- **Fundamental Score** só é calculado para ações/units com dados do Fundamentus
  ou CVM; FIIs, ETFs e BDRs ficam sem score (a metodologia não se aplica).
- **Carteira Quantitativa** considera apenas ações/units com histórico ≥ 200
  pregões e fundamentos — ver docs/01-metodologia.md §16.
