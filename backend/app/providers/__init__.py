"""Data Provider Layer.

Nada acima desta camada conhece um fornecedor específico. O resto da aplicação
depende apenas das interfaces em ``app.providers.base``.
"""

from app.providers.base import (
    DataNotFound,
    FundamentalDataProvider,
    MacroDataProvider,
    MacroPoint,
    MacroSeries,
    MarketDataProvider,
    OHLCVBar,
    PriceQuote,
    ProviderError,
    ProviderRateLimited,
    ProviderUnavailable,
)
from app.providers.registry import ProviderRegistry, get_registry

__all__ = [
    "DataNotFound",
    "FundamentalDataProvider",
    "MacroDataProvider",
    "MacroPoint",
    "MacroSeries",
    "MarketDataProvider",
    "OHLCVBar",
    "PriceQuote",
    "ProviderError",
    "ProviderRateLimited",
    "ProviderRegistry",
    "ProviderUnavailable",
    "get_registry",
]
