# Limitações e problemas conhecidos

Registro honesto do que ainda não funciona ou funciona parcialmente. Alinhado ao
princípio de transparência (docs/00-visao-geral.md).

## Fontes de dados

| Item | Situação | Plano |
|---|---|---|
| **IFIX** (índice de FIIs) | Yahoo não tem série histórica utilizável (`^IFIX.SA` vazio, `IFIX.SA` com 1 ponto). Exibido como "DADO NÃO DISPONÍVEL". | Fase 2: tentar B3 (dado público) ou brapi. |
| **~14 ações não retornam do Yahoo** (EMBR3, ELET3/6, JBSS3, MRFG3, BRFS3, CPLE6, CCRO3, EMBR3, AZUL4, GOLL4, STBP3, STOC3, NTCO3, CRFB3) | Yahoo responde 404/"no data" para esses `.SA` de forma intermitente, mesmo sendo papéis muito líquidos. Marcados como PARTIAL, sem dado inventado. | Fase 2: adicionar `BrapiProvider` como fallback de preço (já previsto na arquitetura). |
| Preços internacionais / commodities | Best-effort via Yahoo. Podem faltar sem aviso; nunca derrubam a ingestão. | Aceitável para V1. |
| Outliers de preço em histórico antigo (pré-2012) | Splits e redenominação de moeda geram "saltos". Detecção de outlier agora só olha os últimos 120 dias. | Fase 2: capturar eventos corporativos (splits/bonificações) da CVM/Yahoo. |
| Market cap | Vem do Yahoo (`fast_info.market_cap`), atualizado por `refresh-asset-info` (lento, semanal). | Fase 2: ações em circulação da CVM (FRE/FCA) para cálculo próprio. |

## Produto

- **Portfolio, Risco, Screener, Comparador, Watchlist**: ainda não implementados
  (Fases 4–6). Aparecem no menu como "Em desenvolvimento".
- **Retorno de carteira** (quando existir) ignora aportes intradiários — ver
  docs/01-metodologia.md §2.
