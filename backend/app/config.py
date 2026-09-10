"""Configuração da aplicação. Lê variáveis de ambiente com prefixo ``PIF_``."""

from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

# Versão da metodologia de cálculo. Toda métrica derivada é carimbada com este
# valor. Ver docs/01-metodologia.md. Alterar SEMPRE que uma fórmula mudar.
METHODOLOGY_VERSION = "2026.1"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="PIF_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    env: str = "development"

    database_url: str = "sqlite:///./pif.db"
    display_tz: str = "America/Sao_Paulo"

    http_timeout_seconds: float = 20.0
    http_max_retries: int = 4
    http_retry_backoff_seconds: float = 1.0
    http_user_agent: str = (
        "PIF/0.1 (+plataforma-inteligencia-financeira; uso informacional)"
    )

    provider_bacen_enabled: bool = True
    provider_ibge_enabled: bool = True
    provider_yahoo_enabled: bool = True
    provider_fundamentus_enabled: bool = True
    provider_cvm_enabled: bool = True
    provider_brapi_enabled: bool = True
    #: token gratuito de brapi.dev (opcional). Sem ele, o BrapiProvider não é registrado.
    brapi_token: str = ""

    cors_origins: str = "http://localhost:3000"

    #: Ao iniciar, se os preços estiverem mais velhos que isto, dispara um
    #: refresh de mercado em background (não bloqueia o boot). 0 desliga.
    auto_refresh_on_startup_hours: float = 12.0

    @property
    def is_production(self) -> bool:
        return self.env == "production"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
