"""DataEnvelope — invólucro padrão de todo dado servido pela API.

Regra do produto: nenhum número aparece sem fonte, data e confiança. Este schema
é a materialização disso. Ver README e docs/00-visao-geral.md.
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field


class Confidence(StrEnum):
    """Confiança no dado — reflete a qualidade da coleta/parsing, não a fonte."""

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    UNAVAILABLE = "unavailable"


class SourceRef(BaseModel):
    """Identificação da origem de um dado."""

    name: str = Field(description="Nome legível da fonte, ex.: 'Banco Central (SGS)'")
    key: str = Field(description="Chave técnica, ex.: 'bacen_sgs'")
    official: bool = Field(description="True se fonte oficial/governamental")
    url: str | None = None
    terms_url: str | None = None


class DataEnvelope[T](BaseModel):
    """Valor + metadados de proveniência.

    - ``as_of``: data/hora de referência do dado (quando ele passou a valer).
    - ``fetched_at``: quando a plataforma buscou o dado da fonte.
    - ``stale``: o dado não pôde ser atualizado; é o último válido conhecido.
    """

    value: T | None
    source: SourceRef
    as_of: datetime | None
    fetched_at: datetime | None
    confidence: Confidence = Confidence.HIGH
    stale: bool = False
    methodology_version: str | None = Field(
        default=None,
        description="Preenchido apenas para dados calculados internamente.",
    )
    note: str | None = None

    @classmethod
    def unavailable(cls, source: SourceRef, note: str | None = None) -> DataEnvelope[T]:
        """Fábrica para 'DADO NÃO DISPONÍVEL' — nunca inventar um valor."""
        return cls(
            value=None,
            source=source,
            as_of=None,
            fetched_at=None,
            confidence=Confidence.UNAVAILABLE,
            note=note or "Dado não disponível.",
        )
