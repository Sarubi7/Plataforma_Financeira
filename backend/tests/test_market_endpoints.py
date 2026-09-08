from datetime import UTC, date, datetime

import pytest

from app.ingestion._common import upsert_indicator_history
from app.services.data_sources import source_id_by_key

FETCHED = datetime(2026, 9, 8, 12, 0, tzinfo=UTC)


@pytest.fixture
def seeded(db):
    """Popula IBOV, USD/BRL, Selic e VIX com histórico curto."""
    bacen = source_id_by_key(db, "bacen_sgs")
    yahoo = source_id_by_key(db, "yahoo_finance")

    upsert_indicator_history(
        db, code="IBOV", name="Ibovespa", unit="pts", category="index",
        points=[(date(2026, 9, 4), 130000.0), (date(2026, 9, 5), 131300.0)],
        source_id=yahoo, fetched_at=FETCHED,
    )
    upsert_indicator_history(
        db, code="USDBRL", name="Dólar (venda)", unit="BRL", category="fx",
        points=[(date(2026, 9, 4), 5.10), (date(2026, 9, 5), 5.14)],
        source_id=bacen, fetched_at=FETCHED,
    )
    upsert_indicator_history(
        db, code="SELIC_META", name="Meta Selic", unit="% a.a.", category="rate",
        points=[(date(2026, 9, 5), 14.0)], source_id=bacen, fetched_at=FETCHED,
    )
    upsert_indicator_history(
        db, code="VIX", name="VIX", unit="pts", category="index",
        points=[(date(2026, 9, 4), 21.0), (date(2026, 9, 5), 22.5)],
        source_id=yahoo, fetched_at=FETCHED,
    )
    db.commit()


def test_overview_cards_have_envelope_and_spark(client, seeded):
    cards = client.get("/market/overview").json()
    by = {c["code"]: c for c in cards}

    assert set(by) == {"IBOV", "IFIX", "USDBRL", "SELIC_META", "SP500"}

    ibov = by["IBOV"]
    assert ibov["data"]["value"] == 131300.0
    assert ibov["data"]["source"]["key"] == "yahoo_finance"
    assert ibov["data"]["fetched_at"] is not None
    assert ibov["change_pct"] == pytest.approx((131300 / 130000 - 1) * 100)
    assert ibov["spark"] == [130000.0, 131300.0]

    # indicadores não coletados aparecem como indisponíveis, nunca inventados
    assert by["IFIX"]["data"]["value"] is None
    assert by["IFIX"]["data"]["confidence"] == "unavailable"


def test_pulse_separates_data_from_reading(client, seeded):
    pulse = client.get("/market/pulse").json()
    assert pulse["reading"] is not None
    assert {d["label"] for d in pulse["data"]} >= {"Renda variável", "Dólar (USD/BRL)"}
    assert pulse["methodology_version"]
    assert "IBOV" in pulse["generated_from"]
    assert pulse["as_of"] == "2026-09-05"


def test_board_groups(client, seeded):
    board = client.get("/market/board").json()
    assert {c["code"] for c in board["brasil"]} == {
        "IBOV", "IFIX", "USDBRL", "SELIC_META", "CDI_DAILY", "IPCA_12M"
    }
    assert any(c["code"] == "SP500" for c in board["internacional"])


def test_what_changed_compares_last_two_points(client, seeded):
    items = {i["code"]: i for i in client.get("/market/what-changed").json()}
    assert "IBOV" in items
    assert items["IBOV"]["previous_value"] == 130000.0
    assert items["IBOV"]["latest_value"] == 131300.0
    assert items["IBOV"]["scope"] == "MERCADO"
    # SELIC_META só tem 1 ponto -> não entra
    assert "SELIC_META" not in items


def test_pulse_empty_when_no_data(client):
    pulse = client.get("/market/pulse").json()
    assert pulse["data"] == []
    assert pulse["reading"] is None
