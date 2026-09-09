"""Routers da API."""

from fastapi import APIRouter

from app.api import (
    assets,
    companies,
    data_status,
    health,
    market,
    model_portfolios,
    portfolio,
    screener,
    technical,
    watchlist,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(market.router)
api_router.include_router(assets.router)
api_router.include_router(technical.router)
api_router.include_router(companies.router)
api_router.include_router(screener.router)
api_router.include_router(portfolio.router)
api_router.include_router(model_portfolios.router)
api_router.include_router(watchlist.router)
api_router.include_router(data_status.router)
