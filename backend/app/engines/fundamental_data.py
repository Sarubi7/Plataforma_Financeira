"""FundamentalDataEngine — normaliza demonstrações da CVM e calcula indicadores.

Fase 2.4 — escopo: empresas NÃO financeiras, demonstração anual (DFP). O plano de
contas padrão (não-financeiro) da CVM é razoavelmente estável:

  DRE  3.01 Receita · 3.02 Custo · 3.03 Lucro Bruto · 3.04 Desp/Rec Op ·
       3.05 EBIT (result. antes do financeiro) · 3.06 Result. Financeiro ·
       3.07 LAIR · 3.08 IR/CS · 3.11 Lucro Líquido
  BPA  1 Ativo Total · 1.01 Ativo Circulante · 1.01.01 Caixa · 1.01.02 Aplicações
  BPP  2.01.04 + 2.02.01 Empréstimos e Financiamentos · 2.03 Patrimônio Líquido
  DFC (MI)  linha "Depreciação/Amortização" (código varia) -> D&A

Fórmulas: docs/01-metodologia.md. ITR trimestral (de-cumulação) fica como próximo
incremento — hoje o histórico é anual.
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import METHODOLOGY_VERSION
from app.models import Company, CompanyFundamentals, FundamentalPeriod
from app.models.base import utcnow
from app.providers.cvm import CVMProvider, CVMStatements
from app.services.data_sources import source_id_by_key

_EXACT = {
    "revenue": ("DRE", "3.01"),
    "cogs": ("DRE", "3.02"),
    "gross_profit": ("DRE", "3.03"),
    "opex": ("DRE", "3.04"),
    "ebit": ("DRE", "3.05"),
    "financial_result": ("DRE", "3.06"),
    "pretax_income": ("DRE", "3.07"),
    "income_tax": ("DRE", "3.08"),
    "net_income": ("DRE", "3.11"),
    "total_assets": ("BPA", "1"),
    "current_assets": ("BPA", "1.01"),
    "cash": ("BPA", "1.01.01"),
    "short_term_investments": ("BPA", "1.01.02"),
    "equity": ("BPP", "2.03"),
}
_DEBT_CODES = [("BPP", "2.01.04"), ("BPP", "2.02.01")]


@dataclass(slots=True)
class PeriodValues:
    fiscal_year: int
    period_end: object
    consolidated: bool
    version: int
    values: dict[str, float | None]


def _pick(st: CVMStatements, group: str, code: str) -> float | None:
    for line in st.lines.get(group, []):
        if line.order == "CURRENT" and line.cd_conta == code:
            return line.value
    return None


def _da(st: CVMStatements) -> float | None:
    total = 0.0
    found = False
    for line in st.lines.get("DFC_MI", []):
        if line.order != "CURRENT":
            continue
        low = line.ds_conta.lower()
        if ("deprecia" in low or "amortiza" in low or "exaust" in low) and line.cd_conta.count(
            "."
        ) >= 2:
            total += line.value
            found = True
    return abs(total) if found else None


def _extract(st: CVMStatements) -> dict[str, float | None]:
    v: dict[str, float | None] = {k: _pick(st, g, c) for k, (g, c) in _EXACT.items()}
    debt_parts = [_pick(st, g, c) for g, c in _DEBT_CODES]
    v["gross_debt"] = sum(p for p in debt_parts if p is not None) if any(
        p is not None for p in debt_parts
    ) else None
    v["d_a"] = _da(st)
    if v.get("ebit") is not None and v.get("d_a") is not None:
        v["ebitda"] = v["ebit"] + v["d_a"]
    else:
        v["ebitda"] = None
    cash = (v.get("cash") or 0) + (v.get("short_term_investments") or 0)
    v["net_debt"] = (v["gross_debt"] - cash) if v.get("gross_debt") is not None else None
    return v


def build_annual_periods(
    provider: CVMProvider, cvm_code: int, years: list[int]
) -> list[PeriodValues]:
    out: list[PeriodValues] = []
    for year in years:
        try:
            st = provider.get_statements(cvm_code, "DFP", year)
        except Exception:  # noqa: BLE001 — um ano ausente não derruba o resto
            st = None
        if st is None or "DRE" not in st.lines:
            continue
        vals = _extract(st)
        if vals.get("revenue") is None and vals.get("net_income") is None:
            continue  # provavelmente banco/seguradora (plano de contas diferente)
        out.append(
            PeriodValues(
                fiscal_year=year,
                period_end=st.dt_refer,
                consolidated=st.consolidated,
                version=st.version,
                values=vals,
            )
        )
    out.sort(key=lambda p: p.fiscal_year)
    return out


def _growth(cur: float | None, prev: float | None) -> float | None:
    if cur is None or prev is None or prev == 0:
        return None
    return cur / prev - 1 if prev > 0 else None


def _cagr(cur: float | None, past: float | None, n: int) -> float | None:
    if cur is None or past is None or cur <= 0 or past <= 0:
        return None
    return (cur / past) ** (1 / n) - 1


def compute_indicators(periods: list[PeriodValues]) -> dict[str, float | None]:
    """Indicadores do período mais recente (usa o ano anterior para médias/crescimento)."""
    if not periods:
        return {}
    cur = periods[-1].values
    prev = periods[-2].values if len(periods) > 1 else {}

    def avg(key: str) -> float | None:
        a, b = cur.get(key), prev.get(key)
        if a is None:
            return None
        return (a + b) / 2 if b is not None else a

    rev = cur.get("revenue")
    ni = cur.get("net_income")
    ebit = cur.get("ebit")
    ebitda = cur.get("ebitda")
    gp = cur.get("gross_profit")
    nd = cur.get("net_debt")
    fin = cur.get("financial_result")
    equity_avg = avg("equity")
    assets_avg = avg("total_assets")

    def ratio(num: float | None, den: float | None) -> float | None:
        return num / den if (num is not None and den) else None

    eff_tax = None
    if cur.get("pretax_income") and cur.get("income_tax") is not None:
        eff_tax = min(max(abs(cur["income_tax"]) / cur["pretax_income"], 0.0), 0.34)
    nopat = ebit * (1 - eff_tax) if (ebit is not None and eff_tax is not None) else ebit
    invested = None
    if cur.get("gross_debt") is not None and cur.get("equity") is not None:
        invested = (
            cur["gross_debt"]
            + cur["equity"]
            - (cur.get("cash") or 0)
            - (cur.get("short_term_investments") or 0)
        )

    ind: dict[str, float | None] = {
        "roe": ratio(ni, equity_avg),
        "roa": ratio(ni, assets_avg),
        "roic": ratio(nopat, invested),
        "gross_margin": ratio(gp, rev),
        "ebit_margin": ratio(ebit, rev),
        "ebitda_margin": ratio(ebitda, rev),
        "net_margin": ratio(ni, rev),
        "revenue_growth_yoy": _growth(rev, prev.get("revenue")),
        "ebitda_growth_yoy": _growth(ebitda, prev.get("ebitda")),
        "net_income_growth_yoy": _growth(ni, prev.get("net_income")),
        "net_debt_ebitda": ratio(nd, ebitda),
        "interest_coverage": (
            ratio(ebit, abs(fin)) if (fin is not None and fin < 0) else None
        ),
        # agregados (para exibição)
        "revenue_ttm": rev,
        "ebit_ttm": ebit,
        "net_income_ttm": ni,
        "total_assets": cur.get("total_assets"),
        "equity": cur.get("equity"),
        "gross_debt": cur.get("gross_debt"),
        "cash": cur.get("cash"),
        "net_debt": cur.get("net_debt"),
    }

    # CAGR de receita (3 e 5 anos)
    by_year = {p.fiscal_year: p.values.get("revenue") for p in periods}
    latest_year = periods[-1].fiscal_year
    if (latest_year - 3) in by_year:
        ind["revenue_cagr_3y"] = _cagr(by_year[latest_year], by_year[latest_year - 3], 3)
    if (latest_year - 5) in by_year:
        ind["revenue_cagr_5y"] = _cagr(by_year[latest_year], by_year[latest_year - 5], 5)
    return {k: v for k, v in ind.items() if v is not None}


def _confidence(ind: dict[str, float | None]) -> str:
    core = ["roe", "net_margin", "ebit_margin", "net_debt_ebitda"]
    have = sum(1 for k in core if ind.get(k) is not None)
    return "high" if have >= 3 else "medium" if have >= 1 else "low"


def persist(
    db: Session, company: Company, periods: list[PeriodValues]
) -> CompanyFundamentals | None:
    """Grava fundamental_periods + a linha internal_calc de company_fundamentals."""
    if not periods:
        return None
    for pv in periods:
        row = db.scalar(
            select(FundamentalPeriod).where(
                FundamentalPeriod.company_id == company.id,
                FundamentalPeriod.period_type == "ANNUAL",
                FundamentalPeriod.fiscal_year == pv.fiscal_year,
                FundamentalPeriod.fiscal_period == "FY",
            )
        )
        if row is None:
            row = FundamentalPeriod(
                company_id=company.id, period_type="ANNUAL",
                fiscal_year=pv.fiscal_year, fiscal_period="FY",
            )
            db.add(row)
        row.period_end = pv.period_end
        row.is_consolidated = pv.consolidated
        row.cvm_version = pv.version
        row.source_key = "cvm"
        row.methodology_version = METHODOLOGY_VERSION
        row.computed_at = utcnow()
        for k, v in pv.values.items():
            if hasattr(row, k):
                setattr(row, k, v)

    ind = compute_indicators(periods)
    if not ind:
        return None

    asset = company.assets[0] if company.assets else None
    if asset is None:
        return None
    cf = db.get(CompanyFundamentals, (asset.id, "internal_calc"))
    if cf is None:
        cf = CompanyFundamentals(asset_id=asset.id, source_key="internal_calc")
        db.add(cf)
    cf.source_id = source_id_by_key(db, "internal_calc")
    cf.ref_date = periods[-1].period_end
    cf.fetched_at = utcnow()
    cf.confidence = _confidence(ind)
    cf.methodology_version = METHODOLOGY_VERSION
    from app.models import FUNDAMENTAL_METRICS

    for m in FUNDAMENTAL_METRICS:
        if m in ind:
            setattr(cf, m, ind[m])
    return cf
