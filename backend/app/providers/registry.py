"""ProviderRegistry — resolução de providers por categoria, com ordem de fallback.

O resto da aplicação pede "um provider de macro" ou "os providers de mercado, em
ordem de preferência" e nunca instancia uma classe concreta.
"""

from __future__ import annotations

from app.config import settings
from app.providers.base import (
    BaseProvider,
    FundamentalDataProvider,
    MacroDataProvider,
    MarketDataProvider,
)


class ProviderRegistry:
    def __init__(self) -> None:
        self._providers: dict[str, BaseProvider] = {}
        #: ordem de preferência por categoria (primeiro = primário)
        self._order: dict[str, list[str]] = {"macro": [], "market": [], "fundamental": []}

    def register(self, provider: BaseProvider, *, primary: bool = False) -> None:
        self._providers[provider.key] = provider
        order = self._order.setdefault(provider.category, [])
        if provider.key in order:
            return
        order.insert(0, provider.key) if primary else order.append(provider.key)

    def get(self, key: str) -> BaseProvider:
        return self._providers[key]

    def chain(self, category: str) -> list[BaseProvider]:
        """Providers da categoria em ordem de preferência (para fallback)."""
        return [self._providers[k] for k in self._order.get(category, [])]

    def primary(self, category: str) -> BaseProvider | None:
        chain = self.chain(category)
        return chain[0] if chain else None

    # atalhos tipados -------------------------------------------------------
    def macro(self) -> MacroDataProvider:
        p = self.primary("macro")
        if p is None:
            raise RuntimeError("Nenhum MacroDataProvider registrado.")
        return p  # type: ignore[return-value]

    def market_chain(self) -> list[MarketDataProvider]:
        return self.chain("market")  # type: ignore[return-value]

    def fundamental_chain(self) -> list[FundamentalDataProvider]:
        return self.chain("fundamental")  # type: ignore[return-value]

    def all(self) -> list[BaseProvider]:
        return list(self._providers.values())


_registry: ProviderRegistry | None = None


def get_registry() -> ProviderRegistry:
    """Registry singleton, montado a partir das flags de configuração."""
    global _registry
    if _registry is not None:
        return _registry

    reg = ProviderRegistry()

    if settings.provider_bacen_enabled:
        from app.providers.bacen import BacenProvider

        reg.register(BacenProvider(), primary=True)

    # Providers das próximas fases entram aqui conforme forem implementados:
    # if settings.provider_ibge_enabled: reg.register(IBGEProvider())
    # if settings.provider_yahoo_enabled: reg.register(YahooFinanceProvider(), primary=True)
    # if settings.provider_fundamentus_enabled: reg.register(FundamentusProvider())
    # if settings.provider_cvm_enabled: reg.register(CVMProvider())

    _registry = reg
    return reg
