"""Data Provider Layer.

Nada acima desta camada conhece um fornecedor específico. O resto da aplicação
depende apenas das interfaces em ``app.providers.base``.
"""

from app.providers.base import (
    AssetInfo,
    DataNotFound,
    FundamentalDataProvider,
    FundamentalDetail,
    FundamentalSnapshot,
    MacroDataProvider,
    MacroPoint,
    MacroSeries,
    MarketDataProvider,
    OHLCVBar,
    PriceHistory,
    PriceQuote,
    ProviderError,
    ProviderRateLimited,
    ProviderUnavailable,
)
from app.providers.registry import ProviderRegistry, get_registry

__all__ = [
    "AssetInfo",
    "DataNotFound",
    "FundamentalDataProvider",
    "FundamentalDetail",
    "FundamentalSnapshot",
    "MacroDataProvider",
    "MacroPoint",
    "MacroSeries",
    "MarketDataProvider",
    "OHLCVBar",
    "PriceHistory",
    "PriceQuote",
    "ProviderError",
    "ProviderRateLimited",
    "ProviderRegistry",
    "ProviderUnavailable",
    "get_registry",
]
