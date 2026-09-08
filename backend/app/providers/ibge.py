"""IBGEProvider — inflação (IPCA) via API SIDRA.

Fonte oficial e gratuita. Tabela 1737 (IPCA - série histórica).
  variável 63   = variação mensal (%)
  variável 2265 = variação acumulada em 12 meses (%)

Estrutura da resposta: ``raw[0]`` é o cabeçalho descritivo; nas linhas de dados o
período do mês está em ``D3C`` (formato AAAAMM) e o valor em ``V`` ("..." = NA).

Doc: https://apidocs.sidra.ibge.gov.br/
Endpoint: https://apisidra.ibge.gov.br/values/t/1737/n1/1/v/{var}/p/all
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from app.models.base import utcnow
from app.providers._http import get_json
from app.providers.base import (
    DataNotFound,
    MacroDataProvider,
    MacroPoint,
    MacroSeries,
    ProviderError,
)

_BASE = "https://apisidra.ibge.gov.br/values/t/1737/n1/1/v/{var}/p/all"


@dataclass(frozen=True, slots=True)
class _Sidra:
    variable: int
    name: str
    unit: str


CATALOG: dict[str, _Sidra] = {
    "IPCA_MONTH": _Sidra(63, "IPCA - variação mensal", "% mês"),
    "IPCA_12M": _Sidra(2265, "IPCA - acumulado 12 meses", "% 12m"),
}


def _period_to_date(period_code: str) -> date | None:
    """'202607' -> 2026-07-01 (primeiro dia do mês de referência)."""
    if len(period_code) != 6 or not period_code.isdigit():
        return None
    year, month = int(period_code[:4]), int(period_code[4:])
    if not 1 <= month <= 12:
        return None
    return date(year, month, 1)


class IBGEProvider(MacroDataProvider):
    key = "ibge_sidra"
    name = "IBGE (SIDRA)"
    official = True

    def list_series(self) -> list[str]:
        return list(CATALOG)

    def health_check(self) -> bool:
        try:
            data = get_json(
                "https://apisidra.ibge.gov.br/values/t/1737/n1/1/v/63/p/last%201"
            )
            return isinstance(data, list) and len(data) >= 2
        except ProviderError:
            return False

    def get_series(
        self, code: str, start: date | None = None, end: date | None = None
    ) -> MacroSeries:
        if code not in CATALOG:
            raise DataNotFound(f"Série IBGE desconhecida: {code!r}")
        meta = CATALOG[code]

        raw = get_json(_BASE.format(var=meta.variable))
        if not isinstance(raw, list) or len(raw) < 2:
            raise DataNotFound(f"SIDRA v/{meta.variable} sem dados.")

        points: list[MacroPoint] = []
        for row in raw[1:]:  # raw[0] é o cabeçalho descritivo
            period = row.get("D3C")  # AAAAMM do mês de referência
            ref = _period_to_date(period) if period else None
            value_str = (row.get("V") or "").strip()
            if ref is None or value_str in ("", "...", "-", "..", "X", "Valor"):
                continue
            try:
                value = float(value_str.replace(",", "."))
            except ValueError:
                continue
            if start and ref < start:
                continue
            if end and ref > end:
                continue
            points.append(MacroPoint(ref_date=ref, value=value))

        points.sort(key=lambda p: p.ref_date)
        if not points:
            raise DataNotFound(f"SIDRA v/{meta.variable} não retornou pontos válidos.")

        return MacroSeries(
            code=code,
            name=meta.name,
            unit=meta.unit,
            category="inflation",
            points=points,
            source_key=self.key,
            fetched_at=utcnow(),
        )
