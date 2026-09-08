"""Health checks: aplicação e providers."""

from __future__ import annotations

from fastapi import APIRouter
from fastapi.concurrency import run_in_threadpool

from app import __version__
from app.config import METHODOLOGY_VERSION, settings
from app.providers.registry import get_registry

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "version": __version__,
        "env": settings.env,
        "methodology_version": METHODOLOGY_VERSION,
    }


@router.get("/health/providers")
async def providers_health() -> dict:
    reg = get_registry()
    results = []
    for p in reg.all():
        try:
            ok = await run_in_threadpool(p.health_check)
        except Exception as exc:  # noqa: BLE001 — health check nunca deve derrubar
            ok = False
            results.append(
                {"key": p.key, "name": p.name, "category": p.category,
                 "official": p.official, "healthy": ok, "error": str(exc)}
            )
            continue
        results.append(
            {"key": p.key, "name": p.name, "category": p.category,
             "official": p.official, "healthy": ok}
        )
    return {"providers": results}
