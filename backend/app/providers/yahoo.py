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

#: campos de ``Ticker.info`` usados pelo motor de Valuation (ver
#: app/engines/valuation.py). Não confundir com fast_info (preço/quote).
_VALUATION_INFO_FIELDS = (
    "beta",
    "freeCashflow",
    "operatingCashflow",
    "totalDebt",
    "totalCash",
    "returnOnEquity",
    "returnOnAssets",
    "debtToEquity",
    "dividendYield",
    "trailingAnnualDividendYield",
    "payoutRatio",
    "targetMeanPrice",
    "targetHighPrice",
    "targetLowPrice",
    "targetMedianPrice",
    "numberOfAnalystOpinions",
    "recommendationMean",
    "recommendationKey",
    "earningsGrowth",
    "revenueGrowth",
    "ebitda",
    "totalRevenue",
    "trailingEps",
    "bookValue",
    "sharesOutstanding",
    "marketCap",
    "currentPrice",
    "sector",
    "industry",
)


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


def _fi_get(fast_info, *keys):
    """Acesso seguro ao FastInfo do yfinance — `__getitem__` levanta KeyError
    para chaves ausentes e nem sempre há `.get`."""
    for key in keys:
        try:
            value = fast_info[key]
        except Exception:  # noqa: BLE001 — FastInfo lança tipos variados
            continue
        if value is not None:
            return value
    return None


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
            fi = yf.Ticker(symbol).fast_info
        except Exception as exc:  # noqa: BLE001 — yfinance levanta tipos variados
            raise ProviderUnavailable(f"Yahoo quote {symbol}: {exc}") from exc

        price = _opt_float(_fi_get(fi, "last_price", "lastPrice"))
        prev = _opt_float(_fi_get(fi, "previous_close", "previousClose"))
        if price is None:
            raise DataNotFound(f"Yahoo sem cotação para {symbol}")

        change_abs = change_pct = None
        if prev:
            change_abs = price - prev
            change_pct = (price / prev - 1) * 100

        # data de referência: última barra diária
        try:
            ref = self.get_history(symbol, _period="5d").bars[-1].bar_date
        except (ProviderUnavailable, DataNotFound):
            ref = date.today()

        return PriceQuote(
            symbol=symbol,
            price=price,
            change_abs=change_abs,
            change_pct=change_pct,
            ref_date=ref,
            day_high=_opt_float(_fi_get(fi, "day_high", "dayHigh")),
            day_low=_opt_float(_fi_get(fi, "day_low", "dayLow")),
            volume=_opt_float(_fi_get(fi, "last_volume", "lastVolume")),
            week52_high=_opt_float(_fi_get(fi, "year_high", "yearHigh")),
            week52_low=_opt_float(_fi_get(fi, "year_low", "yearLow")),
            currency=(_fi_get(fi, "currency") or "BRL"),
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

    # -- history em lote (para ingestão do universo) ------------------
    def get_history_batch(
        self,
        symbols: list[str],
        start: date | None = None,
        end: date | None = None,
        _period: str | None = None,
    ) -> dict[str, PriceHistory]:
        """Uma requisição para vários símbolos (yf.download). Símbolos sem dado
        simplesmente não aparecem no dicionário de retorno."""
        yf = _import_yf()
        if not symbols:
            return {}
        period = _period or ("max" if start is None else None)
        try:
            df = yf.download(
                tickers=symbols,
                start=start.isoformat() if start else None,
                end=end.isoformat() if end else None,
                period=period,
                interval="1d",
                auto_adjust=False,
                actions=False,
                group_by="ticker",
                threads=True,
                progress=False,
            )
        except Exception as exc:  # noqa: BLE001
            raise ProviderUnavailable(f"Yahoo download batch: {exc}") from exc

        if df is None or df.empty:
            return {}

        fetched = utcnow()
        multi = hasattr(df.columns, "levels") and df.columns.nlevels > 1
        out: dict[str, PriceHistory] = {}
        for sym in symbols:
            try:
                sub = df[sym] if multi else df
            except KeyError:
                continue
            sub = sub.dropna(how="all")
            if sub.empty:
                continue
            has_adj = "Adj Close" in sub.columns
            bars = [
                OHLCVBar(
                    bar_date=_to_date(idx),
                    open=_opt_float(row.get("Open")),
                    high=_opt_float(row.get("High")),
                    low=_opt_float(row.get("Low")),
                    close=_opt_float(row.get("Close")),
                    adj_close=_opt_float(row.get("Adj Close") if has_adj else row.get("Close")),
                    volume=_opt_float(row.get("Volume")),
                )
                for idx, row in sub.iterrows()
            ]
            bars = [b for b in bars if b.close is not None]
            if bars:
                bars.sort(key=lambda b: b.bar_date)
                out[sym] = PriceHistory(
                    symbol=sym, bars=bars, source_key=self.key, fetched_at=fetched, adjusted=True
                )
        return out

    # -- asset info ----------------------------------------------------
    def get_asset_info(self, symbol: str) -> AssetInfo:
        yf = _import_yf()
        try:
            fi = yf.Ticker(symbol).fast_info
        except Exception as exc:  # noqa: BLE001
            raise ProviderUnavailable(f"Yahoo info {symbol}: {exc}") from exc
        return AssetInfo(
            symbol=symbol,
            currency=(_fi_get(fi, "currency") or "BRL"),
            market_cap=_opt_float(_fi_get(fi, "market_cap", "marketCap")),
            shares_outstanding=_opt_float(_fi_get(fi, "shares")),
            week52_high=_opt_float(_fi_get(fi, "year_high", "yearHigh")),
            week52_low=_opt_float(_fi_get(fi, "year_low", "yearLow")),
            source_key=self.key,
            fetched_at=utcnow(),
        )

    # -- valuation (campos complementares p/ ValuationEngine) ----------
    def get_valuation_fields(self, symbol: str) -> dict:
        """``Ticker.info`` — beta, FCF, dívida, consenso de analistas etc.

        Fonte NÃO-OFICIAL, sem SLA (ver módulo). Usada só como insumo
        complementar do ValuationEngine (app/engines/valuation.py), nunca como
        fonte de preço — para preço/cotação use ``get_quote``.
        """
        yf = _import_yf()
        try:
            info = yf.Ticker(symbol).info
        except Exception as exc:  # noqa: BLE001
            raise ProviderUnavailable(f"Yahoo info {symbol}: {exc}") from exc
        if not info or info.get("currentPrice") is None:
            raise DataNotFound(f"Yahoo sem dados de valuation para {symbol}")
        return {k: info.get(k) for k in _VALUATION_INFO_FIELDS}

    # -- consenso de mercado (distribuição de recomendações) ------------
    def get_recommendations_trend(self, symbol: str) -> list[dict]:
        """``Ticker.recommendations`` — contagem de compra-forte/compra/neutro/
        venda/venda-forte por período (0m = mês atual, -1m/-2m/-3m = anteriores).

        NÃO há, nesta fonte, a instituição responsável por cada recomendação nem
        os valores individuais de preço-alvo — só os agregados (ver
        get_valuation_fields). Linha ausente ou vazia -> lista vazia, nunca
        inventa contagem.
        """
        yf = _import_yf()
        try:
            df = yf.Ticker(symbol).recommendations
        except Exception as exc:  # noqa: BLE001
            raise ProviderUnavailable(f"Yahoo recommendations {symbol}: {exc}") from exc
        if df is None or df.empty:
            return []
        rows = []
        for _, r in df.iterrows():
            rows.append(
                {
                    "period": str(r.get("period")),
                    "strong_buy": int(r.get("strongBuy") or 0),
                    "buy": int(r.get("buy") or 0),
                    "hold": int(r.get("hold") or 0),
                    "sell": int(r.get("sell") or 0),
                    "strong_sell": int(r.get("strongSell") or 0),
                }
            )
        return rows


def _opt_float(value) -> float | None:
    try:
        if value is None:
            return None
        f = float(value)
        return f if f == f else None  # descarta NaN
    except (TypeError, ValueError):
        return None
