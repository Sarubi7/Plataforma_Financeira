# Plataforma de Inteligência Financeira (PIF)

Plataforma web de inteligência financeira e análise de investimentos para o
mercado brasileiro. Reúne mercado, empresas, análise fundamentalista, análise
técnica, carteira, risco, comparação e watchlists num só ambiente — com foco em
**explicar** (fonte, data, metodologia, contexto), não apenas exibir números.

> **Aviso:** conteúdo informacional. Não constitui recomendação de investimento
> nem consultoria de valores mobiliários.

## Princípios inegociáveis

1. **Nunca inventar dados.** Dado ausente é exibido como "DADO NÃO DISPONÍVEL".
2. **Só fontes gratuitas / públicas / oficiais + cálculos próprios.** Nenhuma
   dependência de serviço pago.
3. **Sem tempo real.** Sempre o dado mais recente disponível, com timestamp e fonte.
4. **Explicabilidade.** Todo score, indicador, risco e insight responde
   "Como foi calculado?".
5. **Histórico imutável.** Séries e snapshots são append-only.

## Stack (MVP)

| Camada | Tecnologia |
|---|---|
| Frontend | Next.js + React + TypeScript |
| Backend | Python 3.12+ / FastAPI |
| Engines (cálculo) | Python + Pandas + NumPy |
| Banco | SQLite (MVP) → PostgreSQL (deploy), via SQLAlchemy 2.0 |
| Ingestão | APScheduler (agendado + on-demand) |
| Cache | in-process / tabela (Redis opcional, pós-MVP) |

## Fontes de dados

| Tipo | Fonte | Prioridade |
|---|---|---|
| Macro (Selic, CDI, PTAX) | Banco Central — API SGS | 1 (oficial) |
| Inflação (IPCA) | IBGE — API SIDRA | 1 (oficial) |
| Cadastro e demonstrações de companhias | CVM — dados.cvm.gov.br | 1 (oficial) |
| Preços, histórico, índices, market cap | Yahoo Finance (`yfinance`) | 3 (não-oficial) |
| Preço BR (fallback) | brapi.dev | 3 (não-oficial) |
| Indicadores fundamentalistas (bootstrap / cross-check / FIIs) | fundamentus.com.br | 3 (não-oficial) |
| Indicadores, múltiplos, técnico, risco, scores | Cálculo interno | 4 (derivado) |

## Estrutura

```
backend/        API FastAPI, camada de providers, engines de cálculo, ingestão
frontend/       Aplicação Next.js (criada após instalar Node.js)
data/seeds/     Universo de ativos, taxonomia setorial, feriados B3
docs/           Visão, metodologia de cálculo, ADRs
```

## Desenvolvimento

Ver [docs/00-visao-geral.md](docs/00-visao-geral.md) para escopo e roadmap e
[backend/README.md](backend/README.md) para rodar o backend.
