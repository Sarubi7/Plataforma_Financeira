"""Seed e acesso ao catálogo de fontes de dados."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import DataSource
from app.schemas.envelope import SourceRef

# Catálogo canônico. É idempotente: rodar de novo só atualiza os metadados.
CATALOG: list[dict] = [
    {
        "key": "bacen_sgs",
        "name": "Banco Central do Brasil (SGS)",
        "category": "macro",
        "official": True,
        "base_url": "https://api.bcb.gov.br/dados/serie/",
        "notes": "Séries temporais: Selic, CDI, câmbio PTAX.",
    },
    {
        "key": "ibge_sidra",
        "name": "IBGE (SIDRA)",
        "category": "macro",
        "official": True,
        "base_url": "https://apisidra.ibge.gov.br/",
        "notes": "IPCA, INPC.",
    },
    {
        "key": "cvm",
        "name": "CVM — Comissão de Valores Mobiliários",
        "category": "fundamental",
        "official": True,
        "base_url": "https://dados.cvm.gov.br/",
        "notes": "Cadastro de companhias, DFP (anual), ITR (trimestral).",
    },
    {
        "key": "yahoo_finance",
        "name": "Yahoo Finance",
        "category": "market",
        "official": False,
        "base_url": "https://finance.yahoo.com/",
        "notes": "Fonte não-oficial, sem SLA. Uso informacional, com cache e fallback.",
    },
    {
        "key": "brapi",
        "name": "brapi.dev",
        "category": "market",
        "official": False,
        "base_url": "https://brapi.dev/",
        "notes": "Fallback de preços BR. Free tier limitado.",
    },
    {
        "key": "fundamentus",
        "name": "Fundamentus",
        "category": "fundamental",
        "official": False,
        "base_url": "https://www.fundamentus.com.br/",
        "notes": (
            "Indicadores fundamentalistas já calculados (metodologia da fonte). "
            "Uso para bootstrap, cross-check e FIIs. Não-oficial."
        ),
    },
    {
        "key": "internal_calc",
        "name": "Cálculo interno (PIF)",
        "category": "derived",
        "official": False,
        "notes": "Indicadores, múltiplos, técnico, risco e scores calculados pela plataforma.",
    },
]

_SOURCE_NAMES = {c["key"]: c["name"] for c in CATALOG}
_SOURCE_OFFICIAL = {c["key"]: c["official"] for c in CATALOG}
_SOURCE_URL = {c["key"]: c.get("base_url") for c in CATALOG}


def ensure_data_sources(db: Session) -> int:
    """Insere/atualiza o catálogo. Retorna quantas fontes existem ao final."""
    existing = {s.key: s for s in db.scalars(select(DataSource))}
    for entry in CATALOG:
        row = existing.get(entry["key"])
        if row is None:
            db.add(DataSource(**entry))
        else:
            for field_, value in entry.items():
                setattr(row, field_, value)
    db.commit()
    return db.query(DataSource).count()


def source_ref(key: str) -> SourceRef:
    """SourceRef para envelopar respostas da API."""
    return SourceRef(
        name=_SOURCE_NAMES.get(key, key),
        key=key,
        official=_SOURCE_OFFICIAL.get(key, False),
        url=_SOURCE_URL.get(key),
    )


def source_id_by_key(db: Session, key: str) -> int | None:
    return db.scalar(select(DataSource.id).where(DataSource.key == key))
