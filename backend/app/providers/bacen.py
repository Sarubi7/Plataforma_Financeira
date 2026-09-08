"""BacenProvider — séries macroeconômicas do Banco Central via API SGS.

Fonte oficial e gratuita. Documentação:
https://dadosabertos.bcb.gov.br/dataset/  ·  SGS: https://www3.bcb.gov.br/sgspub/

Formato do endpoint:
  https://api.bcb.gov.br/dados/serie/bcdata.sgs.{id}/dados?formato=json
    &dataInicial=DD/MM/AAAA&dataFinal=DD/MM/AAAA

Limitação conhecida: séries diárias retornam no máximo ~10 anos por requisição,
então quebramos o intervalo em janelas.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta

from dateutil.relativedelta import relativedelta

from app.models.base import utcnow
from app.providers._http import get_json
from app.providers.base import (
    DataNotFound,
    MacroDataProvider,
    MacroPoint,
    MacroSeries,
    ProviderError,
)

_BASE = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{sid}/dados"


@dataclass(frozen=True, slots=True)
class _Sgs:
    sid: int
    name: str
    unit: str
    category: str
    daily: bool


# Código interno -> série SGS. Ampliar conforme necessário.
CATALOG: dict[str, _Sgs] = {
    "SELIC_META": _Sgs(432, "Meta Selic definida pelo Copom", "% a.a.", "rate", daily=True),
    "SELIC_OVER": _Sgs(1178, "Taxa Selic anualizada (base 252)", "% a.a.", "rate", daily=True),
    "CDI_DAILY": _Sgs(12, "Taxa CDI", "% a.d.", "rate", daily=True),
    "USDBRL": _Sgs(1, "Dólar dos EUA (venda)", "BRL", "fx", daily=True),
    "IPCA_MONTH": _Sgs(433, "IPCA - variação mensal", "% mês", "inflation", daily=False),
    "IPCA_12M": _Sgs(13522, "IPCA - acumulado 12 meses", "% 12m", "inflation", daily=False),
}


def _parse_br_date(s: str) -> date:
    return datetime.strptime(s, "%d/%m/%Y").date()


def _fmt_br_date(d: date) -> str:
    return d.strftime("%d/%m/%Y")


def _windows(start: date, end: date, *, years: int) -> list[tuple[date, date]]:
    out: list[tuple[date, date]] = []
    cur = start
    while cur <= end:
        w_end = min(end, cur + relativedelta(years=years))
        out.append((cur, w_end))
        if w_end >= end:
            break
        cur = w_end + timedelta(days=1)
    return out


class BacenProvider(MacroDataProvider):
    key = "bacen_sgs"
    name = "Banco Central do Brasil (SGS)"
    official = True

    def list_series(self) -> list[str]:
        return list(CATALOG)

    def health_check(self) -> bool:
        try:
            url = _BASE.format(sid=CATALOG["SELIC_META"].sid) + "/ultimos/1"
            data = get_json(url, params={"formato": "json"})
            return bool(data)
        except ProviderError:
            return False

    def get_series(
        self, code: str, start: date | None = None, end: date | None = None
    ) -> MacroSeries:
        if code not in CATALOG:
            raise DataNotFound(f"Série macro desconhecida: {code!r}")
        meta = CATALOG[code]

        end = end or date.today()
        if start is None:
            start = end - relativedelta(years=10) if meta.daily else end - relativedelta(years=20)

        window_years = 9 if meta.daily else 20
        points: list[MacroPoint] = []
        seen: set[date] = set()

        windows = _windows(start, end, years=window_years)
        for w_start, w_end in windows:
            try:
                raw = get_json(
                    _BASE.format(sid=meta.sid),
                    params={
                        "formato": "json",
                        "dataInicial": _fmt_br_date(w_start),
                        "dataFinal": _fmt_br_date(w_end),
                    },
                )
            except DataNotFound:
                # SGS responde 404 quando não há observação na janela — segue.
                continue
            if not isinstance(raw, list):
                continue
            for row in raw:
                try:
                    d = _parse_br_date(row["data"])
                    v = float(str(row["valor"]).replace(",", "."))
                except (KeyError, ValueError):
                    continue
                if d in seen:
                    continue
                seen.add(d)
                points.append(MacroPoint(ref_date=d, value=v))

        points.sort(key=lambda p: p.ref_date)
        if not points:
            raise DataNotFound(f"SGS {meta.sid} não retornou dados no intervalo pedido.")

        return MacroSeries(
            code=code,
            name=meta.name,
            unit=meta.unit,
            category=meta.category,
            points=points,
            source_key=self.key,
            fetched_at=utcnow(),
        )

    def get_latest(self, code: str) -> MacroPoint:
        """Atalho: apenas o ponto mais recente da série."""
        if code not in CATALOG:
            raise DataNotFound(f"Série macro desconhecida: {code!r}")
        meta = CATALOG[code]
        raw = get_json(
            _BASE.format(sid=meta.sid) + "/ultimos/1", params={"formato": "json"}
        )
        if not raw:
            raise DataNotFound(f"SGS {meta.sid} sem valor mais recente.")
        row = raw[-1]
        return MacroPoint(
            ref_date=_parse_br_date(row["data"]),
            value=float(str(row["valor"]).replace(",", ".")),
        )
