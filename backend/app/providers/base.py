"""Interfaces internas da camada de dados + tipos de retorno + exceções.

Implementações concretas (Yahoo, CVM, BACEN, IBGE, Fundamentus) ficam nos módulos
irmãos e são registradas no ``ProviderRegistry``.
"""

from __future__ import annotations

import abc
from dataclasses import dataclass, field
from datetime import date, datetime


# --------------------------------------------------------------------------- #
# Exceções
# --------------------------------------------------------------------------- #
class ProviderError(Exception):
    """Erro genérico de um provider."""


class ProviderUnavailable(ProviderError):
    """A fonte está inacessível (rede, 5xx, timeout). Cabe fallback."""


class ProviderRateLimited(ProviderUnavailable):
    """A fonte recusou por excesso de requisições (429)."""


class DataNotFound(ProviderError):
    """A fonte respondeu, mas não há dado para o que foi pedido (não é erro de rede)."""


# --------------------------------------------------------------------------- #
# Tipos de retorno (agnósticos de fornecedor)
# --------------------------------------------------------------------------- #
@dataclass(frozen=True, slots=True)
class MacroPoint:
    ref_date: date
    value: float


@dataclass(frozen=True, slots=True)
class MacroSeries:
    code: str  # código interno, ex.: "SELIC_META"
    name: str
    unit: str  # "% a.a." | "% a.d." | "BRL" | ...
    category: str  # "rate" | "fx" | "inflation"
    points: list[MacroPoint]
    source_key: str
    fetched_at: datetime

    @property
    def latest(self) -> MacroPoint | None:
        return max(self.points, key=lambda p: p.ref_date) if self.points else None


@dataclass(frozen=True, slots=True)
class PriceQuote:
    symbol: str
    price: float
    change_abs: float | None
    change_pct: float | None
    ref_date: date
    day_high: float | None = None
    day_low: float | None = None
    volume: float | None = None
    week52_high: float | None = None
    week52_low: float | None = None
    currency: str = "BRL"
    source_key: str = ""
    fetched_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class OHLCVBar:
    bar_date: date
    open: float | None
    high: float | None
    low: float | None
    close: float | None
    adj_close: float | None
    volume: float | None


@dataclass(frozen=True, slots=True)
class PriceHistory:
    symbol: str
    bars: list[OHLCVBar]
    source_key: str
    fetched_at: datetime
    adjusted: bool = True


@dataclass(frozen=True, slots=True)
class AssetInfo:
    symbol: str
    name: str | None = None
    currency: str = "BRL"
    market_cap: float | None = None
    shares_outstanding: float | None = None
    week52_high: float | None = None
    week52_low: float | None = None
    sector_raw: str | None = None
    source_key: str = ""
    fetched_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class FundamentalSnapshot:
    """Indicadores fundamentalistas já calculados por uma fonte externa
    (ex.: Fundamentus). Usados para bootstrap/cross-check/FII — nunca
    apresentados como cálculo próprio."""

    symbol: str
    ref_date: date | None
    indicators: dict[str, float | None]  # ex.: {"roe": 0.18, "pl": 7.4, ...}
    source_key: str
    fetched_at: datetime
    raw: dict[str, str] = field(default_factory=dict)


# --------------------------------------------------------------------------- #
# Interfaces
# --------------------------------------------------------------------------- #
class BaseProvider(abc.ABC):
    key: str
    name: str
    official: bool = False
    category: str  # "market" | "fundamental" | "macro"

    @abc.abstractmethod
    def health_check(self) -> bool:
        """Retorna True se a fonte respondeu a uma sondagem barata."""


class MacroDataProvider(BaseProvider):
    category = "macro"

    @abc.abstractmethod
    def list_series(self) -> list[str]:
        """Códigos internos que este provider sabe buscar."""

    @abc.abstractmethod
    def get_series(
        self, code: str, start: date | None = None, end: date | None = None
    ) -> MacroSeries: ...


class MarketDataProvider(BaseProvider):
    category = "market"

    #: capacidades declaradas — o frontend esconde recursos não suportados
    supports_intraday: bool = False
    supports_adjusted: bool = True

    @abc.abstractmethod
    def get_quote(self, symbol: str) -> PriceQuote: ...

    @abc.abstractmethod
    def get_history(
        self, symbol: str, start: date | None = None, end: date | None = None
    ) -> PriceHistory: ...

    @abc.abstractmethod
    def get_asset_info(self, symbol: str) -> AssetInfo: ...


class FundamentalDataProvider(BaseProvider):
    category = "fundamental"

    #: True se entrega indicadores já calculados (não dados contábeis brutos)
    provides_computed_indicators: bool = False

    @abc.abstractmethod
    def get_fundamental_snapshot(self, symbol: str) -> FundamentalSnapshot: ...
