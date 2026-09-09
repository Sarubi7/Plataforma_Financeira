from datetime import date, timedelta

import pytest

from app.engines.technical import compute_reading, compute_series


def _dates(n: int) -> list[date]:
    start = date(2020, 1, 1)
    return [start + timedelta(days=i) for i in range(n)]


def test_sma_and_ema_basic():
    closes = [float(x) for x in range(1, 61)]  # 1..60, linear
    s = compute_series(_dates(60), closes, [None] * 60, sma_periods=(5, 10, 20))
    # SMA(5) do último ponto = média de 56..60 = 58
    assert s.sma[5][-1] == pytest.approx(58.0)
    assert s.sma[5][3] is None  # sem 5 pontos ainda
    # EMA segue a série linear crescente, perto mas abaixo do último valor
    assert 55 < s.ema[5][-1] < 60


def test_rsi_extremes():
    up = [float(x) for x in range(1, 40)]  # só sobe
    s = compute_series(_dates(39), up, [None] * 39)
    assert s.rsi[-1] is not None and s.rsi[-1] > 99

    down = [float(x) for x in range(40, 1, -1)]  # só cai
    s2 = compute_series(_dates(39), down, [None] * 39)
    assert s2.rsi[-1] is not None and s2.rsi[-1] < 1


def test_macd_sign_follows_momentum():
    # sobe forte e depois estabiliza -> MACD positivo perto do fim
    closes = [100 + i * 2 for i in range(40)] + [180.0] * 20
    s = compute_series(_dates(60), closes, [None] * 60)
    assert s.macd[45] is not None and s.macd[45] > 0


def test_trend_reading_alta():
    # série crescente longa -> close > SMA20 > SMA50 > SMA200, SMA50 subindo
    closes = [50 + i * 0.5 for i in range(320)]
    s = compute_series(_dates(320), closes, [None] * 320)
    r = compute_reading(s)
    assert r.trend == "Alta"
    assert r.price_vs_sma == {20: "acima", 50: "acima", 200: "acima"}
    assert "SMA20" in " ".join(r.rules)
    assert r.insight.endswith(".")
    assert r.methodology_version


def test_trend_reading_baixa():
    closes = [200 - i * 0.5 for i in range(320)]
    s = compute_series(_dates(320), closes, [None] * 320)
    r = compute_reading(s)
    assert r.trend == "Baixa"
    assert "abaixo" in r.insight.lower()


def test_trend_reading_lateral_when_choppy():
    closes = [100 + (5 if i % 2 else -5) for i in range(320)]
    s = compute_series(_dates(320), closes, [None] * 320)
    r = compute_reading(s)
    assert r.trend == "Lateral"
