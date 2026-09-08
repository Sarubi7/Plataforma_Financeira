"""Modelos SQLAlchemy. Importar daqui registra tudo no metadata da Base."""

from app.models.asset import Asset
from app.models.company import Company
from app.models.data_source import DataSource
from app.models.logs import DataQualityIssue, DataUpdateLog
from app.models.market import MarketIndicator, MarketIndicatorHistory
from app.models.price import AssetPriceHistory, AssetPriceLatest

__all__ = [
    "Asset",
    "AssetPriceHistory",
    "AssetPriceLatest",
    "Company",
    "DataQualityIssue",
    "DataSource",
    "DataUpdateLog",
    "MarketIndicator",
    "MarketIndicatorHistory",
]
