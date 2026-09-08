"""Seed do universo de ativos a partir de data/seeds/assets.csv."""

from __future__ import annotations

import csv
import re
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Asset, Company

_SEEDS_DIR = Path(__file__).resolve().parents[3] / "data" / "seeds"
_ASSETS_CSV = _SEEDS_DIR / "assets.csv"

_FINANCIAL_SECTORS = {"Bancos", "Serviços Financeiros"}
_CLASS_SUFFIX = re.compile(r"\s+(ON|PN|PNA|PNB|PNC|UNT|UNT N2|DR[1-3])\b.*$", re.IGNORECASE)


def _company_name(asset_name: str) -> str:
    return _CLASS_SUFFIX.sub("", asset_name).strip() or asset_name


def seed_assets(db: Session, csv_path: Path | None = None) -> tuple[int, int]:
    """Idempotente. Retorna (nº de empresas, nº de ativos) após o seed."""
    path = csv_path or _ASSETS_CSV
    with path.open(encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))

    companies: dict[str, Company] = {
        c.trade_name or c.corporate_name: c for c in db.scalars(select(Company))
    }
    existing_assets = {a.ticker: a for a in db.scalars(select(Asset))}

    for row in rows:
        ticker = row["ticker"].strip().upper()
        asset_type = row["type"].strip().upper()
        sector = row["sector"].strip()
        subsector = (row.get("subsector") or "").strip() or None
        is_fii_or_etf = asset_type in ("FII", "ETF")

        company = None
        if not is_fii_or_etf:
            comp_name = _company_name(row["name"])
            company = companies.get(comp_name)
            if company is None:
                company = Company(
                    corporate_name=comp_name,
                    trade_name=comp_name,
                    sector=sector,
                    subsector=subsector,
                    segment=sector,
                    is_financial=sector in _FINANCIAL_SECTORS,
                )
                db.add(company)
                db.flush()
                companies[comp_name] = company
            else:
                company.sector = company.sector or sector
                company.subsector = company.subsector or subsector

        asset = existing_assets.get(ticker)
        if asset is None:
            asset = Asset(ticker=ticker)
            db.add(asset)
            existing_assets[ticker] = asset

        asset.yahoo_symbol = row["yahoo_symbol"].strip()
        asset.name = row["name"].strip()
        asset.type = asset_type
        asset.universe_tier = int(row.get("universe_tier") or 3)
        asset.currency = "BRL"
        asset.is_active = True
        asset.status = "ACTIVE"
        asset.company_id = company.id if company else None
        # FII/ETF guardam o setor direto no "name" da empresa? Não — ficam sem company.
        if is_fii_or_etf:
            asset.company_id = None

    db.commit()
    return db.query(Company).count(), db.query(Asset).count()


# Setor exibível para qualquer ativo (com ou sem company).
def asset_sector(asset: Asset) -> str | None:
    if asset.company and asset.company.sector:
        return asset.company.sector
    if asset.type == "FII":
        return "Fundo Imobiliário"
    if asset.type == "ETF":
        return "ETF"
    return None
