"""Construção dinâmica do universo de ativos da B3.

Fontes:
- Fundamentus ``resultado.php``      -> ações e units (com liquidez > 0)
- Fundamentus ``fii_resultado.php``  -> FIIs (com liquidez > 0)
- ``data/seeds/etfs.csv``            -> ETFs (curado)
- ``data/seeds/bdrs.csv``            -> BDRs (curado; somente preços)
- ``data/seeds/assets.csv``          -> OVERRIDES curados (nome, setor, subsetor,
  tier, yahoo_symbol) para os papéis do núcleo — vencem qualquer inferência.

Nome e setor dos papéis não curados chegam vazios/placeholder e são preenchidos
depois pelo job de fundamentos (``detalhes.php`` traz Empresa/Setor/Subsetor).

Idempotente. Papéis que somem das fontes viram ``is_active=False`` /
``status='DELISTED'`` — a linha e o histórico de preços são preservados.
"""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import Asset, Company
from app.providers.fundamentus import FundamentusProvider
from app.services.assets import _FINANCIAL_SECTORS, _company_name

_SEEDS_DIR = Path(__file__).resolve().parents[3] / "data" / "seeds"
_OVERRIDES_CSV = _SEEDS_DIR / "assets.csv"
_ETFS_CSV = _SEEDS_DIR / "etfs.csv"
_BDRS_CSV = _SEEDS_DIR / "bdrs.csv"

_ROOT_RE = re.compile(r"^([A-Z]{4})")
_BDR_SUFFIX_RE = re.compile(r"3[1-9]$|4[0-9]$")  # BDR: termina em 31–49 (ex.: AURA33, AAPL34)
_MIN_STOCK_LIQUIDITY = 0.0  # R$ em 2 meses; > 0 = negociada de fato
_MIN_FII_LIQUIDITY = 0.0    # R$/dia


@dataclass(slots=True)
class UniverseResult:
    total: int = 0
    created: int = 0
    reactivated: int = 0
    deactivated: int = 0
    by_type: dict[str, int] = field(default_factory=dict)
    source_failures: list[str] = field(default_factory=list)


@dataclass(slots=True)
class _Target:
    ticker: str
    type: str
    name: str | None
    sector: str | None
    subsector: str | None
    yahoo_symbol: str
    universe_tier: int
    curated: bool = False


def _root(ticker: str) -> str:
    m = _ROOT_RE.match(ticker)
    return m.group(1) if m else ticker[:4]


def _read_csv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def _load_overrides() -> dict[str, _Target]:
    out: dict[str, _Target] = {}
    for row in _read_csv(_OVERRIDES_CSV):
        tk = row["ticker"].strip().upper()
        out[tk] = _Target(
            ticker=tk,
            type=row["type"].strip().upper(),
            name=row["name"].strip() or None,
            sector=(row.get("sector") or "").strip() or None,
            subsector=(row.get("subsector") or "").strip() or None,
            yahoo_symbol=(row.get("yahoo_symbol") or f"{tk}.SA").strip(),
            universe_tier=int(row.get("universe_tier") or 3),
            curated=True,
        )
    return out


def _stock_targets(
    prov: FundamentusProvider, overrides: dict[str, _Target], etf_tickers: set[str]
) -> list[_Target]:
    rows = prov._fetch_resultado(force=True)  # noqa: SLF001 — uso interno deliberado
    targets: list[_Target] = []
    for ticker, rec in rows.items():
        tk = ticker.upper()
        if (rec.get("liquidity_2m") or 0.0) <= _MIN_STOCK_LIQUIDITY:
            continue
        if tk in etf_tickers:
            continue
        ov = overrides.get(tk)
        if ov is None and _BDR_SUFFIX_RE.search(tk):
            asset_type = "BDR"  # BDR listada no resultado.php (ex.: AURA33)
        elif ov:
            asset_type = ov.type
        else:
            asset_type = "UNIT" if tk.endswith("11") else "STOCK"
        targets.append(
            _Target(
                ticker=tk,
                type=asset_type,
                name=ov.name if ov else None,
                sector=ov.sector if ov else None,
                subsector=ov.subsector if ov else None,
                yahoo_symbol=ov.yahoo_symbol if ov else f"{tk}.SA",
                universe_tier=ov.universe_tier if ov else 3,
                curated=bool(ov),
            )
        )
    return targets


def _fii_targets(
    prov: FundamentusProvider, overrides: dict[str, _Target]
) -> list[_Target]:
    out: list[_Target] = []
    for tk, seg, liq in prov.list_fiis():
        if liq <= _MIN_FII_LIQUIDITY:
            continue
        ov = overrides.get(tk)
        out.append(
            _Target(
                ticker=tk,
                type="FII",
                name=ov.name if ov and ov.name else None,
                sector="Fundo Imobiliário",
                subsector=(ov.subsector if ov and ov.subsector else seg or None),
                yahoo_symbol=ov.yahoo_symbol if ov else f"{tk}.SA",
                universe_tier=3,
                curated=bool(ov),
            )
        )
    return out


def _csv_targets(path: Path, asset_type: str, overrides: dict[str, _Target]) -> list[_Target]:
    out: list[_Target] = []
    for row in _read_csv(path):
        tk = row["ticker"].strip().upper()
        ov = overrides.get(tk)
        out.append(
            _Target(
                ticker=tk,
                type=asset_type,
                name=(row.get("name") or "").strip() or (ov.name if ov else None),
                sector=(row.get("sector") or "").strip() or (ov.sector if ov else None),
                subsector=(row.get("subsector") or "").strip() or None,
                yahoo_symbol=(row.get("yahoo_symbol") or f"{tk}.SA").strip(),
                universe_tier=int(row.get("universe_tier") or 3),
                curated=bool(ov),
            )
        )
    return out


def build_universe(db: Session) -> UniverseResult:
    overrides = _load_overrides()
    etf_targets = _csv_targets(_ETFS_CSV, "ETF", overrides)
    bdr_targets = _csv_targets(_BDRS_CSV, "BDR", overrides)
    etf_tickers = {t.ticker for t in etf_targets}

    prov = FundamentusProvider()
    result = UniverseResult()

    targets: list[_Target] = list(etf_targets) + list(bdr_targets)
    try:
        targets += _stock_targets(prov, overrides, etf_tickers)
    except Exception as exc:  # noqa: BLE001
        result.source_failures.append(f"resultado.php: {exc}")
    try:
        targets += _fii_targets(prov, overrides)
    except Exception as exc:  # noqa: BLE001
        result.source_failures.append(f"fii_resultado.php: {exc}")

    # papéis curados que não vieram de nenhuma fonte (ex.: sem liquidez agora)
    seen = {t.ticker for t in targets}
    for tk, ov in overrides.items():
        if tk not in seen:
            targets.append(ov)

    by_ticker: dict[str, _Target] = {}
    for t in targets:
        by_ticker.setdefault(t.ticker, t)  # 1ª ocorrência vence (ETF/BDR/curado antes)

    existing = {a.ticker: a for a in db.scalars(select(Asset).options(selectinload(Asset.company)))}
    companies_by_name = {
        (c.trade_name or c.corporate_name): c for c in db.scalars(select(Company))
    }
    root_to_company: dict[str, Company] = {}
    for a in existing.values():
        if a.company is not None:
            root_to_company.setdefault(_root(a.ticker), a.company)

    for tk, t in by_ticker.items():
        needs_company = t.type in ("STOCK", "UNIT", "BDR")
        company: Company | None = None
        if needs_company:
            company = _resolve_company(
                db, t, existing.get(tk), companies_by_name, root_to_company
            )

        asset = existing.get(tk)
        if asset is None:
            asset = Asset(ticker=tk)
            db.add(asset)
            existing[tk] = asset
            result.created += 1
        elif not asset.is_active:
            result.reactivated += 1

        asset.yahoo_symbol = t.yahoo_symbol
        if t.name and (not asset.name or asset.name == tk or t.curated):
            asset.name = t.name
        elif not asset.name:
            asset.name = tk
        asset.type = t.type
        if t.curated or not asset.universe_tier:
            asset.universe_tier = t.universe_tier
        asset.currency = "BRL"
        asset.is_active = True
        asset.status = "ACTIVE"
        asset.company_id = company.id if company else None

        if company is not None:
            if t.sector and (t.curated or not company.sector):
                company.sector = t.sector
                company.segment = company.segment or t.sector
                company.is_financial = t.sector in _FINANCIAL_SECTORS
            if t.subsector and (t.curated or not company.subsector):
                company.subsector = t.subsector

        result.by_type[t.type] = result.by_type.get(t.type, 0) + 1

    # desativa o que sumiu das fontes
    for tk, asset in existing.items():
        if tk not in by_ticker and asset.is_active:
            asset.is_active = False
            asset.status = "DELISTED"
            result.deactivated += 1

    db.commit()
    result.total = db.query(Asset).filter(Asset.is_active.is_(True)).count()
    return result


def _resolve_company(
    db: Session,
    t: _Target,
    existing_asset: Asset | None,
    companies_by_name: dict[str, Company],
    root_to_company: dict[str, Company],
) -> Company:
    if existing_asset is not None and existing_asset.company is not None:
        root_to_company.setdefault(_root(t.ticker), existing_asset.company)
        return existing_asset.company

    root = _root(t.ticker)
    if root in root_to_company:
        return root_to_company[root]

    if t.name:
        name = _company_name(t.name)
        comp = companies_by_name.get(name)
        if comp is not None:
            root_to_company[root] = comp
            return comp
    else:
        name = root

    comp = Company(
        corporate_name=name,
        trade_name=name,
        sector=t.sector,
        subsector=t.subsector,
        segment=t.sector,
        is_financial=bool(t.sector and t.sector in _FINANCIAL_SECTORS),
    )
    db.add(comp)
    db.flush()
    companies_by_name[name] = comp
    root_to_company[root] = comp
    return comp
