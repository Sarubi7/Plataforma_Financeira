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
| Universo de ações e FIIs (com filtro de liquidez) | fundamentus.com.br (`resultado.php`, `fii_resultado.php`) | 3 (não-oficial) |
| Indicadores fundamentalistas (bootstrap / cross-check / FIIs) | fundamentus.com.br | 3 (não-oficial) |
| Indicadores, múltiplos, técnico, risco, scores | Cálculo interno | 4 (derivado) |

## Estrutura

```
backend/        API FastAPI, camada de providers, engines de cálculo, ingestão
frontend/       Aplicação Next.js
data/seeds/     Universo de ativos, taxonomia setorial, códigos CVM
data/raw/cvm/   Cache dos ZIPs de demonstrações da CVM (gerado; gitignored)
docs/           Visão, metodologia de cálculo, planos de fase, ADRs
```

## Módulos (MVP entregue)

Dashboard · Mercado · Empresas · Screener · Página da Empresa (Fundamentos,
Valuation — Graham/Owner Earnings/DCF/Margem de Segurança, Técnico) · Análise
Técnica · Comparador · Carteira · Risk Center · Watchlist · Carteira
Quantitativa com histórico · Comparar Carteiras (V1.1). Ver `docs/00-visao-geral.md`.

## Como rodar

**Requisitos:** Python 3.12+ e Node.js 20+.

```bash
# 1. Backend
cd backend
python -m venv .venv && source .venv/Scripts/activate   # Windows Git Bash
pip install -r requirements-dev.txt
cp .env.example .env
alembic upgrade head

# 2. Popular a base (primeira vez; ~20–30 min — baixa o histórico de ~850 papéis)
python -m scripts.manage build-universe         # universo completo da B3 (Fundamentus + ETF/BDR)
python -m scripts.manage refresh-all            # macro + índices + preços + FIIs
python -m scripts.manage refresh-fundamentals   # indicadores + nome/setor (Fundamentus)
python -m scripts.manage refresh-fii            # DY / P/VP dos FIIs
python -m scripts.manage refresh-cvm            # cálculo próprio (CVM, Camada 1)
python -m scripts.manage refresh-asset-info     # market cap (lento)
python -m scripts.manage refresh-valuation      # valor justo + margem de segurança

# 3. Servir
uvicorn app.main:app --reload --port 8000       # API em :8000/docs
```

```bash
# 4. Frontend (outro terminal)
cd frontend
npm install
npm run dev                                     # app em :3000
```

Atualização contínua:

- **Botão "Atualizar dados"** na topbar — dispara o refresh de mercado (macro,
  índices, preços, FII) em segundo plano; a UI acompanha o progresso. Precisa do
  backend no ar.
- **Auto-refresh no startup** — ao subir, se os preços estiverem com mais de
  `PIF_AUTO_REFRESH_ON_STARTUP_HOURS` (padrão 12h), o backend atualiza sozinho
  em background. Defina `0` para desligar.
- **Atalho "Atualizar Dados PIF"** — um `.bat`/atalho na área de trabalho que
  roda `python -m scripts.manage atualizar-tudo`: universo + mercado +
  fundamentos (Fundamentus) + CVM + market cap, nessa ordem, com log na tela.
  Não precisa do backend rodando (fala direto com o banco); pode levar 15–30
  min. É o "atualizar tudo" sob demanda, sem depender de agendamento.
- **Scheduler** (opcional, processo próprio): `python -m scripts.manage run-scheduler`
  — mercado 2×/dia em dias úteis; universo + fundamentos + FII + CVM 1×/semana.

## Documentação

- [docs/00-visao-geral.md](docs/00-visao-geral.md) — escopo, roadmap, riscos
- [docs/01-metodologia.md](docs/01-metodologia.md) — todas as fórmulas (fonte única de verdade)
- [docs/known-issues.md](docs/known-issues.md) — limitações conhecidas
- [backend/README.md](backend/README.md) — detalhes do backend
