from sqlalchemy import select

from app.models import Asset, Company
from app.services.assets import asset_sector, seed_assets


def test_seed_is_idempotent_and_links_share_classes(db):
    companies1, assets1 = seed_assets(db)
    companies2, assets2 = seed_assets(db)
    assert (companies1, assets1) == (companies2, assets2)
    assert assets1 > 50

    petr3 = db.scalar(select(Asset).where(Asset.ticker == "PETR3"))
    petr4 = db.scalar(select(Asset).where(Asset.ticker == "PETR4"))
    assert petr3.company_id is not None
    assert petr3.company_id == petr4.company_id  # mesma empresa

    company = db.get(Company, petr3.company_id)
    assert company.sector == "Petróleo e Gás"
    assert company.is_financial is False


def test_banks_flagged_financial(db):
    seed_assets(db)
    itub4 = db.scalar(select(Asset).where(Asset.ticker == "ITUB4"))
    assert db.get(Company, itub4.company_id).is_financial is True


def test_fii_and_etf_have_no_company_but_have_sector(db):
    seed_assets(db)
    hglg = db.scalar(select(Asset).where(Asset.ticker == "HGLG11"))
    bova = db.scalar(select(Asset).where(Asset.ticker == "BOVA11"))
    assert hglg.company_id is None
    assert bova.company_id is None
    assert asset_sector(hglg) == "Fundo Imobiliário"
    assert asset_sector(bova) == "ETF"
