"""YahooFinanceProvider — preços, histórico e índices via ``yfinance``.

FONTE NÃO-OFICIAL. Sem SLA, sem garantia de disponibilidade, termos de uso
indefinidos. Uso informacional, com cache e fallback. A aplicação NUNCA deve
depender exclusivamente deste provider — ver docs/00-visao-geral.md.
"""

from __future__ import annotations

import logging
from datetime import date, datetime

from app.models.base import utcnow
from app.providers.base import (
    AssetInfo,
    DataNotFound,
    MarketDataProvider,
    OHLCVBar,
    PriceHistory,
    PriceQuote,
    ProviderUnavailable,
)

logging.getLogger("yfinance").setLevel(logging.CRITICAL)

# Código interno de indicador -> símbolo Yahoo.
# Categoria: index (br/us) | fx | commodity.
INDEX_SYMBOLS: dict[str, tuple[str, str, str, str]] = {
    # code:        (yahoo,     nome,                      unidade,   categoria)
    "IBOV": ("^BVSP", "Ibovespa", "pts", "index"),
    "IFIX": ("^IFIX.SA", "IFIX - Fundos Imobiliários", "pts", "index"),
    "SP500": ("^GSPC", "S&P 500", "pts", "index"),
    "NASDAQ": ("^IXIC", "Nasdaq Composite", "pts", "index"),
    "DOW": ("^DJI", "Dow Jones Industrial Average", "pts", "index"),
    "VIX": ("^VIX", "CBOE Volatility Index (VIX)", "pts", "index"),
    "USDBRL_SPOT": ("BRL=X", "Dólar/Real (spot)", "BRL", "fx"),
    "GOLD": ("GC=F", "Ouro (futuro)", "USD/oz", "commodity"),
    "WTI": ("CL=F", "Petróleo WTI (futuro)", "USD/bbl", "commodity"),
    "BRENT": ("BZ=F", "Petróleo Brent (futuro)", "USD/bbl", "commodity"),
}

#: indicadores considerados "best-effort" — indisponibilidade não é falha crítica
BEST_EFFORT_CODES = {"SP500", "NASDAQ", "DOW", "VIX", "GOLD", "WTI", "BRENT"}


def _import_yf():
    try:
        import yfinance as yf
    except ImportError as exc:  # pragma: no cover
        raise ProviderUnavailable("yfinance não instalado") from exc
    return yf


def _to_date(value) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return datetime.fromisoformat(str(value)[:10]).date()


class YahooFinanceProvider(MarketDataProvider):
    key = "yahoo_finance"
    name = "Yahoo Finance"
    official = False
    supports_intraday = False  # conservador; intradiário do Yahoo é limitado
    supports_adjusted = True

    def health_check(self) -> bool:
        try:
            hist = self.get_history("^BVSP", start=None, end=None, _period="5d")
            return len(hist.bars) > 0
        except (ProviderUnavailable, DataNotFound):
            return False

    # -- quote ------------------------------------------------------------
    def get_quote(self, symbol: str) -> PriceQuote:
        yf = _import_yf()
        try:
            ticker = yf.Ticker(symbol)
            fi = ticker.fast_info
            price = fi.get("last_price") or fi.get("lastPrice")
            prev = fi.get("previous_close") or fi.get("previousClose")
        except Exception as exc:  # noqa: BLE001 — yfinance levanta tipos variados
            raise ProviderUnavailable(f"Yahoo quote {symbol}: {exc}") from exc

        if price is None:
            raise DataNotFound(f"Yahoo sem cotação para {symbol}")

        change_abs = change_pct = None
        if prev:
            change_abs = float(price) - float(prev)
            change_pct = (float(price) / float(prev) - 1) * 100

        # data de referência: última barra diária
        try:
            ref = self.get_history(symbol, _period="5d").bars[-1].bar_date
        except (ProviderUnavailable, DataNotFound):
            ref = date.today()

        return PriceQuote(
            symbol=symbol,
            price=float(price),
            change_abs=change_abs,
            change_pct=change_pct,
            ref_date=ref,
            day_high=_opt_float(fi.get("day_high") or fi.get("dayHigh")),
            day_low=_opt_float(fi.get("day_low") or fi.get("dayLow")),
            volume=_opt_float(fi.get("last_volume") or fi.get("lastVolume")),
            week52_high=_opt_float(fi.get("year_high") or fi.get("yearHigh")),
            week52_low=_opt_float(fi.get("year_low") or fi.get("yearLow")),
            currency=(fi.get("currency") or "BRL"),
            source_key=self.key,
            fetched_at=utcnow(),
        )

    # -- history --------------------------------------------------------
    def get_history(
        self,
        symbol: str,
        start: date | None = None,
        end: date | None = None,
        _period: str | None = None,
    ) -> PriceHistory:
        yf = _import_yf()
        period = _period or ("max" if start is None else None)
        try:
            df = yf.Ticker(symbol).history(
                start=start.isoformat() if start else None,
                end=end.isoformat() if end else None,
                period=period,
                interval="1d",
                auto_adjust=False,
                actions=False,
                raise_errors=False,
            )
        except Exception as exc:  # noqa: BLE001
            raise ProviderUnavailable(f"Yahoo history {symbol}: {exc}") from exc

        if df is None or df.empty:
            raise DataNotFound(f"Yahoo sem histórico para {symbol}")

        has_adj = "Adj Close" in df.columns
        bars: list[OHLCVBar] = []
        for idx, row in df.iterrows():
            bars.append(
                OHLCVBar(
                    bar_date=_to_date(idx),
                    open=_opt_float(row.get("Open")),
                    high=_opt_float(row.get("High")),
                    low=_opt_float(row.get("Low")),
                    close=_opt_float(row.get("Close")),
                    adj_close=_opt_float(row.get("Adj Close") if has_adj else row.get("Close")),
                    volume=_opt_float(row.get("Volume")),
                )
            )
        bars.sort(key=lambda b: b.bar_date)
        return PriceHistory(
            symbol=symbol, bars=bars, source_key=self.key, fetched_at=utcnow(), adjusted=True
        )

    # -- asset info ----------------------------------------------------
    def get_asset_info(self, symbol: str) -> AssetInfo:
        yf = _import_yf()
        try:
            fi = yf.Ticker(symbol).fast_info
        except Exception as exc:  # noqa: BLE001
            raise ProviderUnavailable(f"Yahoo info {symbol}: {exc}") from exc
        return AssetInfo(
            symbol=symbol,
            currency=(fi.get("currency") or "BRL"),
            market_cap=_opt_float(fi.get("market_cap") or fi.get("marketCap")),
            shares_outstanding=_opt_float(fi.get("shares")),
            week52_high=_opt_float(fi.get("year_high") or fi.get("yearHigh")),
            week52_low=_opt_float(fi.get("year_low") or fi.get("yearLow")),
            source_key=self.key,
            fetched_at=utcnow(),
        )


def _opt_float(value) -> float | None:
    try:
        if value is None:
            return None
        f = float(value)
        return f if f == f else None  # descarta NaN
    except (TypeError, ValueError):
        return None
