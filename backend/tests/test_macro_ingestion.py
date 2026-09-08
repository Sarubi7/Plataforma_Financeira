from datetime import UTC, date, datetime

import pytest
from sqlalchemy import select

from app.ingestion.macro import refresh_macro
from app.models import MarketIndicator, MarketIndicatorHistory
from app.models.logs import DataUpdateLog
from app.providers.base import MacroPoint, MacroSeries, ProviderUnavailable


def _fake_series(code: str) -> MacroSeries:
    return MacroSeries(
        code=code,
        name="Meta Selic definida pelo Copom",
        unit="% a.a.",
        category="rate",
        points=[
            MacroPoint(ref_date=date(2026, 9, 1), value=10.50),
            MacroPoint(ref_date=date(2026, 9, 8), value=10.65),
        ],
        source_key="bacen_sgs",
        fetched_at=datetime(2026, 9, 8, 12, 0, tzinfo=UTC),
    )


def test_refresh_macro_writes_indicator_history_and_log(db, monkeypatch):
    monkeypatch.setattr(
        "app.providers.bacen.BacenProvider.get_series",
        lambda self, code, start=None, end=None: _fake_series(code),
    )

    result = refresh_macro(db, codes=["SELIC_META"], triggered_by="USER")

    assert result.status == "SUCCESS"
    assert result.ok == ["SELIC_META"]
    assert result.rows == 2

    ind = db.scalar(select(MarketIndicator).where(MarketIndicator.code == "SELIC_META"))
    assert ind is not None
    assert ind.latest_value == 10.65
    assert ind.latest_ref_date == date(2026, 9, 8)
    assert ind.latest_change_pct == pytest.approx((10.65 / 10.50 - 1) * 100)

    hist = db.scalars(
        select(MarketIndicatorHistory).where(MarketIndicatorHistory.indicator_id == ind.id)
    ).all()
    assert len(hist) == 2

    log = db.scalar(
        select(DataUpdateLog).where(DataUpdateLog.scope == "SELIC_META").order_by(DataUpdateLog.id.desc())
    )
    assert log.status == "SUCCESS"
    assert log.finished_at is not None


def test_refresh_macro_is_incremental(db, monkeypatch):
    monkeypatch.setattr(
        "app.providers.bacen.BacenProvider.get_series",
        lambda self, code, start=None, end=None: _fake_series(code),
    )
    refresh_macro(db, codes=["SELIC_META"])
    second = refresh_macro(db, codes=["SELIC_META"])

    # mesma série re-buscada: nenhum ponto novo, sem duplicação
    assert second.rows == 0
    ind = db.scalar(select(MarketIndicator).where(MarketIndicator.code == "SELIC_META"))
    hist = db.scalars(
        select(MarketIndicatorHistory).where(MarketIndicatorHistory.indicator_id == ind.id)
    ).all()
    assert len(hist) == 2


def test_refresh_macro_records_failure(db, monkeypatch):
    def boom(self, code, start=None, end=None):
        raise ProviderUnavailable("SGS fora do ar")

    monkeypatch.setattr("app.providers.bacen.BacenProvider.get_series", boom)

    result = refresh_macro(db, codes=["SELIC_META"], triggered_by="SCHEDULE")

    assert result.status == "FAILED"
    assert "SELIC_META" in result.failed
    log = db.scalar(
        select(DataUpdateLog).where(DataUpdateLog.scope == "SELIC_META").order_by(DataUpdateLog.id.desc())
    )
    assert log.status == "FAILED"
    assert "fora do ar" in log.error_text
