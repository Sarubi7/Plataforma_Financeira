# ADR 0001 — SQLite no MVP, PostgreSQL no deploy

**Status:** aceito · **Data:** 2026-09-08

## Contexto

A máquina de desenvolvimento não tem Docker nem PostgreSQL instalados. A
preferência original de stack era PostgreSQL. O volume de dados do MVP é modesto
(~180 ativos × ~10 anos de preços diários ≈ 450 mil linhas; demonstrações e
indicadores na casa das dezenas de milhares de linhas).

## Decisão

Usar **SQLite** (arquivo local, zero-config) no MVP, com acesso exclusivamente
via **SQLAlchemy 2.0** e migrações via Alembic. Nenhum SQL específico de
fornecedor no código.

Regras para manter a portabilidade:

- Tipos de coluna via SQLAlchemy (`Numeric`, `DateTime(timezone=True)`, `JSON`).
- Sem particionamento nativo agora; usar índices e, quando necessário, tabelas
  separadas por natureza (`asset_prices` "atual" vs. `asset_price_history`).
- Datas/horas sempre em UTC no banco; conversão para America/Sao_Paulo na borda.
- `JSON` para campos semiestruturados (`components_json`, `settings_json`) —
  suportado por SQLite e Postgres.
- Evitar `SELECT ... FOR UPDATE` e afins; concorrência de escrita é do worker de
  ingestão (serializado).

## Consequências

- **+** Setup imediato, sem serviços externos, sem custo.
- **+** Testes rápidos (banco em memória).
- **−** Escritas concorrentes limitadas — aceitável: só o worker escreve dados de
  mercado, e de forma serializada.
- **−** Alguns recursos (particionamento declarativo, tipos ricos) só chegam no
  Postgres. Planejado para a fase de deploy.

## Migração para PostgreSQL

1. Trocar `DATABASE_URL` para `postgresql+psycopg://...`.
2. Rodar as migrações Alembic (as mesmas).
3. Migrar dados com script de cópia tabela a tabela (ou recarregar via ingestão).
4. Adicionar particionamento por ano nas tabelas `*_history` (migração dedicada).
