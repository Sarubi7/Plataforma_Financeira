"""load_fundamentals deve mesclar fontes campo a campo, não escolher uma linha inteira.

Regressão: o cálculo próprio (internal_calc, via CVM) nunca deriva múltiplos de
mercado (P/L, P/VP, Dividend Yield, Liquidez Corrente...) — dependem de preço e
proventos, fora do escopo das demonstrações financeiras. Antes desta correção,
qualquer ativo com linha internal_calc perdia esses indicadores mesmo quando o
Fundamentus os tinha (ex.: PETR4, VALE3 e outros blue chips cobertos pela CVM).
"""

from datetime import UTC, date, datetime

import pytest
from sqlalchemy import select

from app.engines.scoring import compute_fundamental_scores
from app.models import Asset, CompanyFundamentals
from app.services.assets import seed_assets
from app.services.data_sources import source_id_by_key
from app.services.fundamentals import load_fundamentals

FETCHED = datetime(2026, 9, 8, tzinfo=UTC)


@pytest.fixture
def dual_source(db):
    seed_assets(db)
    asset = db.scalar(select(Asset).where(Asset.ticker == "PETR4"))
    fund_sid = source_id_by_key(db, "fundamentus")
    internal_sid = source_id_by_key(db, "internal_calc")
    db.add(
        CompanyFundamentals(
            asset_id=asset.id, source_key="fundamentus", source_id=fund_sid,
            ref_date=date(2026, 6, 30), fetched_at=FETCHED, confidence="medium",
            roe=0.20, pl=4.6, pvp=1.3, dividend_yield=0.077, current_ratio=0.9,
        )
    )
    db.add(
        CompanyFundamentals(
            asset_id=asset.id, source_key="internal_calc", source_id=internal_sid,
            ref_date=date(2025, 12, 31), fetched_at=FETCHED, confidence="high",
            roe=0.28, net_margin=0.22,  # internal_calc nunca computa pl/pvp/dividend_yield
        )
    )
    db.commit()
    return db, asset.id


def test_merge_falls_back_to_fundamentus_for_market_multiples(dual_source):
    db, asset_id = dual_source
    f = load_fundamentals(db, [asset_id])[asset_id]
    assert f.source_key == "internal_calc"  # fonte preferida continua "dona" da linha
    assert f.roe == 0.28  # internal_calc tem o dado -> não cai para o fallback
    assert f.pl == 4.6  # internal_calc não computa -> vem do Fundamentus
    assert f.pvp == 1.3
    assert f.dividend_yield == 0.077
    assert f.current_ratio == 0.9


def test_merge_never_persists_fallback_into_original_row(dual_source):
    db, asset_id = dual_source
    load_fundamentals(db, [asset_id])  # objeto mesclado é transitório
    db.commit()
    internal = db.get(CompanyFundamentals, (asset_id, "internal_calc"))
    assert internal.dividend_yield is None  # a linha real na base não foi contaminada
    assert internal.pl is None


def test_score_is_written_to_the_real_internal_calc_row(dual_source):
    db, asset_id = dual_source
    compute_fundamental_scores(db)
    internal = db.get(CompanyFundamentals, (asset_id, "internal_calc"))
    fundamentus = db.get(CompanyFundamentals, (asset_id, "fundamentus"))
    assert internal.fundamental_score is not None
    assert fundamentus.fundamental_score is None  # score vai para a fonte primária, não a de fallback
