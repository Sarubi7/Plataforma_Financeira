"""Ingestão de fundamentos oficiais (CVM) — cálculo próprio para a Camada 1.

Só empresas NÃO financeiras. Resolve o CD_CVM (cache em ``companies.cvm_code``),
baixa os DFP anuais, normaliza, calcula indicadores e cruza com o Fundamentus.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.engines.fundamental_data import build_annual_periods, persist
from app.models import Asset, Company, CompanyFundamentals
from app.models.base import utcnow
from app.models.logs import DataQualityIssue, DataUpdateLog
from app.providers.base import ProviderError
from app.providers.cvm import CVMProvider
from app.providers.registry import get_registry
from app.services.data_sources import source_id_by_key


# Overrides ticker -> CD_CVM (usados só quando a resolução automática falha).
# Preenchidos a partir de data/seeds/cvm_codes.csv, se existir.
def _load_overrides() -> dict[str, int]:
    import csv
    from pathlib import Path

    path = Path(__file__).resolve().parents[3] / "data" / "seeds" / "cvm_codes.csv"
    if not path.exists():
        return {}
    out: dict[str, int] = {}
    with path.open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            try:
                out[row["ticker"].strip().upper()] = int(row["cvm_code"])
            except (KeyError, ValueError):
                continue
    return out


CVM_CODE_OVERRIDES = _load_overrides()
_MIN_YEAR_SPAN = 8  # anos de DFP a buscar


@dataclass(slots=True)
class CVMRefreshResult:
    companies: int = 0
    resolved: int = 0
    computed: int = 0
    unresolved: list[str] = field(default_factory=list)
    no_data: list[str] = field(default_factory=list)
    crosscheck_flags: int = 0

    @property
    def status(self) -> str:
        if self.computed == 0:
            return "FAILED"
        return "PARTIAL" if (self.unresolved or self.no_data) else "SUCCESS"


_CROSSCHECK = {
    "roe": 0.25,
    "net_margin": 0.25,
    "ebit_margin": 0.30,
    "net_debt_ebitda": 0.50,
    "gross_margin": 0.20,
}


def _crosscheck(db: Session, asset: Asset, internal: CompanyFundamentals) -> int:
    other = db.get(CompanyFundamentals, (asset.id, "fundamentus"))
    if other is None:
        return 0
    flags = 0
    for metric, tol in _CROSSCHECK.items():
        a, b = getattr(internal, metric), getattr(other, metric)
        if a is None or b is None or abs(b) < 1e-6:
            continue
        rel = abs(a - b) / abs(b)
        if rel > tol:
            ref = f"{asset.ticker}:{metric}"
            exists = db.scalar(
                select(DataQualityIssue.id).where(
                    DataQualityIssue.entity == "fundamental_crosscheck",
                    DataQualityIssue.entity_ref == ref,
                    DataQualityIssue.resolved.is_(False),
                )
            )
            if exists:
                continue
            db.add(
                DataQualityIssue(
                    entity="fundamental_crosscheck",
                    entity_ref=ref,
                    issue_type="INCONSISTENT_SERIES",
                    severity="LOW",
                    details={
                        "metric": metric,
                        "internal_calc": round(a, 4),
                        "fundamentus": round(b, 4),
                        "rel_diff_pct": round(rel * 100, 1),
                    },
                )
            )
            flags += 1
    return flags


def refresh_cvm_fundamentals(
    db: Session, tickers: list[str] | None = None, *, triggered_by: str = "SCHEDULE"
) -> CVMRefreshResult:
    registry = get_registry()
    provider = next((p for p in registry.all() if isinstance(p, CVMProvider)), None)
    result = CVMRefreshResult()
    if provider is None:
        return result

    stmt = (
        select(Company)
        .options(selectinload(Company.assets))
        .where(Company.is_financial.is_(False))
    )
    companies = list(db.scalars(stmt))
    if tickers:
        wanted = {t.upper() for t in tickers}
        companies = [c for c in companies if any(a.ticker in wanted for a in c.assets)]
    # só empresas com ativo do universo e da Camada 1/2
    companies = [
        c for c in companies if any(a.is_active and a.universe_tier <= 2 for a in c.assets)
    ]
    result.companies = len(companies)

    log = DataUpdateLog(
        source_id=source_id_by_key(db, provider.key), source_key=provider.key,
        entity="fundamentals_cvm", scope="all" if not tickers else ",".join(sorted(tickers))[:120],
        triggered_by=triggered_by,
    )
    db.add(log)
    db.commit()

    this_year = date.today().year
    years = list(range(this_year - _MIN_YEAR_SPAN, this_year + 1))

    for company in companies:
        primary = next((a for a in company.assets if a.is_active), None)
        ticker = primary.ticker if primary else company.trade_name

        code = company.cvm_code and int(company.cvm_code) if company.cvm_code else None
        if code is None:
            code = CVM_CODE_OVERRIDES.get(ticker)
        if code is None:
            code = provider.resolve_cvm_code(
                company.trade_name or company.corporate_name, company.cnpj
            )
        if code is None:
            result.unresolved.append(ticker)
            continue

        company.cvm_code = str(code)
        result.resolved += 1

        try:
            periods = build_annual_periods(provider, code, years)
        except ProviderError:
            result.no_data.append(ticker)
            continue
        if not periods:
            result.no_data.append(ticker)
            continue

        cf = persist(db, company, periods)
        if cf is None:
            result.no_data.append(ticker)
            continue
        result.computed += 1
        if primary:
            result.crosscheck_flags += _crosscheck(db, primary, cf)
        db.commit()

    # recalcula os scores (agora priorizando internal_calc)
    try:
        from app.engines.scoring import compute_fundamental_scores

        compute_fundamental_scores(db)
    except Exception:  # noqa: BLE001
        pass

    log.status = result.status
    log.rows_affected = result.computed
    log.finished_at = utcnow()
    db.commit()
    return result
