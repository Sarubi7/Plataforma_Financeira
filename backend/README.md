# Backend — Plataforma de Inteligência Financeira

FastAPI + SQLAlchemy 2.0. Camada de providers de dados, engines de cálculo e
worker de ingestão.

## Requisitos

- Python 3.12+ (testado em 3.14)

## Setup

```bash
cd backend
python -m venv .venv
# Windows (PowerShell):
.venv\Scripts\Activate.ps1
# Windows (Git Bash):
source .venv/Scripts/activate

pip install -r requirements-dev.txt
cp .env.example .env
```

## Rodar

```bash
uvicorn app.main:app --reload --port 8000
```

- API: http://localhost:8000
- Docs (OpenAPI): http://localhost:8000/docs
- Health: http://localhost:8000/health

## Testes

```bash
pytest
ruff check .
```

## Estrutura

```
app/
  config.py          Configuração (pydantic-settings, prefixo PIF_)
  database.py        Engine, sessão, Base declarativa
  models/            Entidades SQLAlchemy (append-only para histórico)
  schemas/           Pydantic — inclui o DataEnvelope padrão
  providers/         Data Provider Layer
    base.py          Interfaces + tipos de retorno + exceções
    registry.py      ProviderRegistry (resolução + fallback)
    bacen.py         BACEN SGS (Selic, CDI, PTAX) — oficial
    ibge.py          IBGE SIDRA (IPCA) — oficial
    yahoo.py         Yahoo Finance (preços, índices) — não-oficial
    fundamentus.py   Fundamentus (indicadores fundamentalistas) — não-oficial
    cvm.py           CVM (cadastro, DFP, ITR) — oficial
  engines/           Analytics, Risk, Technical, Fundamental, Scoring
  ingestion/         Scheduler + jobs de atualização
  api/               Routers FastAPI
```

## Princípios de código

- Nada acima da camada de providers conhece "Yahoo" ou "CVM".
- Toda resposta de dado usa o `DataEnvelope` (value + source + as_of + fetched_at
  + confidence + methodology_version).
- Datas/horas em UTC no banco.
- Tabelas `*_history` e `*_snapshots` são **append-only**.
- Cálculos são puros e determinísticos, versionados por `methodology_version`.
