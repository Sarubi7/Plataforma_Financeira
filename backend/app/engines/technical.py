"""TechnicalEngine — indicadores técnicos calculados internamente.

Sobre o fechamento ajustado (Adj Close) diário. Fórmulas: docs/01-metodologia.md §13.
Sem previsões, sem recomendações — só cálculo e leitura por regras transparentes.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

import numpy as np
import pandas as pd

from app.config import METHODOLOGY_VERSION

DEFAULT_SMA = (20, 50, 200)
RSI_PERIOD = 14
MACD_FAST, MACD_SLOW, MACD_SIGNAL = 12, 26, 9
BB_PERIOD, BB_STD = 20, 2.0


@dataclass(slots=True)
class TechnicalSeries:
    dates: list[date]
    close: list[float]
    volume: list[float | None]
    sma: dict[int, list[float | None]]
    ema: dict[int, list[float | None]]
    rsi: list[float | None]
    macd: list[float | None]
    macd_signal: list[float | None]
    macd_hist: list[float | None]
    bb_upper: list[float | None]
    bb_mid: list[float | None]
    bb_lower: list[float | None]


@dataclass(slots=True)
class TechnicalReading:
    trend: str  # "Alta" | "Baixa" | "Lateral"
    rsi_value: float | None
    rsi_zone: str  # "sobrevendido" | "neutro" | "sobrecomprado"
    macd_state: str  # "acima do sinal" | "abaixo do sinal" | "—"
    price_vs_sma: dict[int, str]  # {20: "acima", 50: "abaixo", ...}
    insight: str
    rules: list[str] = field(default_factory=list)
    methodology_version: str = METHODOLOGY_VERSION


def _sma(s: pd.Series, n: int) -> pd.Series:
    return s.rolling(n, min_periods=n).mean()


def _ema(s: pd.Series, n: int) -> pd.Series:
    """EMA com semente na SMA(n): antes de n pregões não há valor."""
    if len(s) < n:
        return pd.Series([np.nan] * len(s), index=s.index)
    seed = float(s.iloc[:n].mean())
    alpha = 2 / (n + 1)
    out = [np.nan] * (n - 1) + [seed]
    for v in s.iloc[n:]:
        out.append(alpha * float(v) + (1 - alpha) * out[-1])
    return pd.Series(out, index=s.index)


def _rsi(s: pd.Series, n: int = RSI_PERIOD) -> pd.Series:
    delta = s.diff()
    gain = delta.clip(lower=0.0)
    loss = -delta.clip(upper=0.0)
    avg_gain = gain.ewm(alpha=1 / n, min_periods=n, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / n, min_periods=n, adjust=False).mean()
    rs = avg_gain / avg_loss
    return 100 - 100 / (1 + rs)


def _macd(s: pd.Series) -> tuple[pd.Series, pd.Series, pd.Series]:
    macd = s.ewm(span=MACD_FAST, adjust=False).mean() - s.ewm(span=MACD_SLOW, adjust=False).mean()
    signal = macd.ewm(span=MACD_SIGNAL, adjust=False).mean()
    return macd, signal, macd - signal


def _bollinger(s: pd.Series) -> tuple[pd.Series, pd.Series, pd.Series]:
    mid = s.rolling(BB_PERIOD, min_periods=BB_PERIOD).mean()
    std = s.rolling(BB_PERIOD, min_periods=BB_PERIOD).std(ddof=0)
    return mid + BB_STD * std, mid, mid - BB_STD * std


def _clean(s: pd.Series) -> list[float | None]:
    return [None if pd.isna(v) else round(float(v), 4) for v in s]


def compute_series(
    dates: list[date], closes: list[float], volumes: list[float | None],
    sma_periods: tuple[int, ...] = DEFAULT_SMA,
) -> TechnicalSeries:
    close = pd.Series(closes, dtype="float64")
    macd, signal, hist = _macd(close)
    up, mid, low = _bollinger(close)
    return TechnicalSeries(
        dates=dates,
        close=[round(c, 4) for c in closes],
        volume=volumes,
        sma={n: _clean(_sma(close, n)) for n in sma_periods},
        ema={n: _clean(_ema(close, n)) for n in sma_periods},
        rsi=_clean(_rsi(close)),
        macd=_clean(macd),
        macd_signal=_clean(signal),
        macd_hist=_clean(hist),
        bb_upper=_clean(up),
        bb_mid=_clean(mid),
        bb_lower=_clean(low),
    )


def _last(values: list[float | None]) -> float | None:
    for v in reversed(values):
        if v is not None:
            return v
    return None


def compute_reading(series: TechnicalSeries) -> TechnicalReading:
    close = _last(series.close)
    sma20 = _last(series.sma.get(20, []))
    sma50 = _last(series.sma.get(50, []))
    sma200 = _last(series.sma.get(200, []))
    rsi = _last(series.rsi)
    macd = _last(series.macd)
    signal = _last(series.macd_signal)

    rules: list[str] = []
    price_vs = {}
    for n, val in ((20, sma20), (50, sma50), (200, sma200)):
        if close is not None and val is not None:
            price_vs[n] = "acima" if close >= val else "abaixo"

    # regra de tendência (docs/01-metodologia.md §13)
    slope50 = None
    s50 = [v for v in series.sma.get(50, []) if v is not None]
    if len(s50) >= 6:
        slope50 = s50[-1] - s50[-6]
    trend = "Lateral"
    if None not in (close, sma20, sma50, sma200):
        if close > sma20 > sma50 > sma200 and (slope50 or 0) > 0:
            trend = "Alta"
            rules.append("close > SMA20 > SMA50 > SMA200 e SMA50 subindo")
        elif close < sma20 < sma50 < sma200 and (slope50 or 0) < 0:
            trend = "Baixa"
            rules.append("close < SMA20 < SMA50 < SMA200 e SMA50 caindo")
        else:
            rules.append("médias não alinhadas -> lateral")

    rsi_zone = "neutro"
    if rsi is not None:
        rsi_zone = "sobrevendido" if rsi <= 30 else "sobrecomprado" if rsi >= 70 else "neutro"
        rules.append(f"RSI(14) = {rsi:.0f} ({rsi_zone})")

    macd_state = "—"
    if macd is not None and signal is not None:
        macd_state = "acima do sinal" if macd >= signal else "abaixo do sinal"
        rules.append(f"MACD {macd_state}")

    # texto por template (sem previsão)
    parts: list[str] = []
    if trend == "Alta":
        above = [str(n) for n, s in price_vs.items() if s == "acima"]
        parts.append(
            f"O preço está acima das médias móveis de {', '.join(above)} períodos"
            if above
            else "O preço está em tendência de alta pelas médias móveis"
        )
    elif trend == "Baixa":
        parts.append("O preço está abaixo das principais médias móveis")
    else:
        parts.append("As médias móveis não estão alinhadas (configuração lateral)")
    if rsi is not None:
        parts.append(f"o RSI(14) está em {rsi:.0f}, na faixa {rsi_zone}")
    if macd_state != "—":
        parts.append(f"o MACD encontra-se {macd_state}")
    insight = ("; ".join(parts) + ".") if parts else "Dados insuficientes para leitura técnica."

    return TechnicalReading(
        trend=trend,
        rsi_value=round(rsi, 1) if rsi is not None else None,
        rsi_zone=rsi_zone,
        macd_state=macd_state,
        price_vs_sma=price_vs,
        insight=insight,
        rules=rules,
    )
