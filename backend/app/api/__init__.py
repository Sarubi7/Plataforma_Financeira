"""Routers da API."""

from fastapi import APIRouter

from app.api import assets, data_status, health, market

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(market.router)
api_router.include_router(assets.router)
api_router.include_router(data_status.router)
