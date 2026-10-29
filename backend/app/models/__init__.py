"""Modelos SQLAlchemy. Importar daqui registra tudo no metadata da Base."""

from app.models.asset import Asset
from app.models.company import Company
from app.models.data_source import DataSource
from app.models.fundamental_period import FundamentalPeriod
from app.models.fundamentals import FUNDAMENTAL_METRICS, CompanyFundamentals
from app.models.logs import DataQualityIssue, DataUpdateLog
from app.models.market import MarketIndicator, MarketIndicatorHistory
from app.models.model_portfolio_snapshot import ModelPortfolioSnapshot
from app.models.portfolio import Portfolio, PortfolioPosition, PortfolioSnapshot
from app.models.price import AssetPriceHistory, AssetPriceLatest
from app.models.watchlist import Watchlist, WatchlistItem

__all__ = [
    "FUNDAMENTAL_METRICS",
    "Asset",
    "AssetPriceHistory",
    "AssetPriceLatest",
    "Company",
    "CompanyFundamentals",
    "DataQualityIssue",
    "DataSource",
    "DataUpdateLog",
    "FundamentalPeriod",
    "MarketIndicator",
    "MarketIndicatorHistory",
    "ModelPortfolioSnapshot",
    "Portfolio",
    "PortfolioPosition",
    "PortfolioSnapshot",
    "Watchlist",
    "WatchlistItem",
]
