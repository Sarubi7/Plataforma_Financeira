"""Cliente HTTP compartilhado pelos providers: timeout, User-Agent, retry/backoff."""

from __future__ import annotations

from typing import Any

import httpx
from tenacity import (
    RetryError,
    Retrying,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from app.config import settings
from app.providers.base import (
    DataNotFound,
    ProviderError,
    ProviderRateLimited,
    ProviderUnavailable,
)

_client: httpx.Client | None = None


def get_client() -> httpx.Client:
    global _client
    if _client is None:
        _client = httpx.Client(
            timeout=settings.http_timeout_seconds,
            headers={"User-Agent": settings.http_user_agent},
            follow_redirects=True,
        )
    return _client


class _Retryable(Exception):
    """Erro transitório — vale a pena tentar de novo."""


def _do(method: str, url: str, **kwargs: Any) -> httpx.Response:
    try:
        resp = get_client().request(method, url, **kwargs)
    except (httpx.TransportError, httpx.TimeoutException) as exc:
        raise _Retryable(str(exc)) from exc
    if resp.status_code == 429:
        raise _Retryable("HTTP 429 (rate limited)")
    if resp.status_code >= 500:
        raise _Retryable(f"HTTP {resp.status_code}")
    return resp


def request(method: str, url: str, **kwargs: Any) -> httpx.Response:
    """Faz a requisição com retry. Converte falhas persistentes em erros de provider."""
    retrying = Retrying(
        retry=retry_if_exception_type(_Retryable),
        stop=stop_after_attempt(settings.http_max_retries),
        wait=wait_exponential(
            multiplier=settings.http_retry_backoff_seconds, min=0, max=20
        ),
        reraise=True,
    )
    try:
        resp = retrying(_do, method, url, **kwargs)
    except _Retryable as exc:
        msg = str(exc)
        if "429" in msg:
            raise ProviderRateLimited(msg) from exc
        raise ProviderUnavailable(msg) from exc
    except RetryError as exc:  # pragma: no cover - reraise=True evita, mas por segurança
        raise ProviderUnavailable(str(exc)) from exc

    # 4xx nunca são transitórios. 404 costuma significar "sem dado para o pedido"
    # (ex.: SGS sem observação no intervalo) — não deve derrubar uma ingestão.
    if resp.status_code == 404:
        raise DataNotFound(f"HTTP 404 em {resp.request.url}")
    if 400 <= resp.status_code < 500:
        raise ProviderError(f"HTTP {resp.status_code} em {resp.request.url}")
    return resp


def get_json(url: str, params: dict | None = None) -> Any:
    resp = request("GET", url, params=params)
    try:
        return resp.json()
    except ValueError as exc:
        raise ProviderError(f"Resposta não-JSON de {url}") from exc


def get_text(url: str, params: dict | None = None) -> str:
    return request("GET", url, params=params).text
