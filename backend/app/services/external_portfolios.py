"""Importa carteiras recomendadas de consultores/corretoras (texto público de
agregadores) e materializa cada uma como uma `Portfolio` real
(`is_external_reference=True`) — reaproveita toda a infraestrutura de
composição/risco/performance/comparação já existente, sem fórmula nova.

Fluxo: `preview_import` busca e extrai (nunca salva) -> o usuário revisa/edita na
tela -> `save_import` persiste só o que foi confirmado. Ver
app/ingestion/external_portfolios.py para as limitações do parser.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ingestion.external_portfolios import ParsedArticle, parse_article
from app.models import Asset, AssetPriceHistory, AssetPriceLatest, ExternalPortfolio, Portfolio
from app.models.base import utcnow
from app.services import portfolio as svc

NOTIONAL = 100_000.0
MIN_TICKERS = 3


@dataclass(slots=True)
class HouseSelection:
    house: str
    tickers: list[str]


def preview_import(db: Session, url: str) -> ParsedArticle:
    known = {a.ticker for a in db.scalars(select(Asset))}
    return parse_article(url, known)


def list_external_portfolios(db: Session) -> list[ExternalPortfolio]:
    return list(
        db.scalars(select(ExternalPortfolio).order_by(ExternalPortfolio.reference_month.desc()))
    )


def _price_near(db: Session, ticker: str, on_or_after: date) -> float | None:
    """Preço de fechamento (nominal, não ajustado) do 1º pregão em/após a data —
    aproximação honesta do "preço pago" na época da recomendação. Sem isso
    (ativo sem histórico naquela janela), cai para o preço mais recente."""
    asset = db.scalar(select(Asset).where(Asset.ticker == ticker.upper()))
    if asset is None:
        return None
    row = db.scalar(
        select(AssetPriceHistory.close)
        .where(
            AssetPriceHistory.asset_id == asset.id,
            AssetPriceHistory.date >= on_or_after,
            AssetPriceHistory.date <= on_or_after + timedelta(days=10),
        )
        .order_by(AssetPriceHistory.date.asc())
        .limit(1)
    )
    if row is not None:
        return float(row)
    latest = db.scalar(select(AssetPriceLatest.price).where(AssetPriceLatest.asset_id == asset.id))
    return float(latest) if latest is not None else None


def save_import(
    db: Session,
    *,
    url: str,
    source_name: str,
    reference_month: date,
    houses: list[HouseSelection],
) -> list[Portfolio]:
    """Para cada casa com >= MIN_TICKERS ativos válidos, cria/atualiza a Portfolio
    materializada (nocional fixo, peso igual entre os ativos) e o registro de
    proveniência (`ExternalPortfolio`). Idempotente por (house, reference_month)."""
    ref_month_start = reference_month.replace(day=1)
    result: list[Portfolio] = []

    for h in houses:
        tickers = sorted({t.upper() for t in h.tickers})
        if len(tickers) < MIN_TICKERS:
            continue

        ext = db.scalar(
            select(ExternalPortfolio).where(
                ExternalPortfolio.house == h.house,
                ExternalPortfolio.reference_month == ref_month_start,
            )
        )
        if ext is not None:
            portfolio = db.get(Portfolio, ext.portfolio_id)
        else:
            portfolio = Portfolio(
                name=f"{h.house} ({ref_month_start:%m/%Y})",
                is_default=False,
                is_external_reference=True,
            )
            db.add(portfolio)
            db.commit()
            db.refresh(portfolio)
            ext = ExternalPortfolio(
                portfolio_id=portfolio.id,
                house=h.house,
                source_name=source_name,
                source_url=url,
                reference_month=ref_month_start,
                fetched_at=utcnow(),
            )
            db.add(ext)
            db.commit()

        weight_pct = 100.0 / len(tickers)
        wanted = set(tickers)
        for pos in list(portfolio.positions):
            if pos.asset.ticker not in wanted:
                svc.remove_position(db, portfolio, pos.asset.ticker)
        for ticker in tickers:
            price = _price_near(db, ticker, ref_month_start)
            if not price or price <= 0:
                continue
            qty = NOTIONAL * weight_pct / 100 / price
            svc.upsert_position(
                db,
                portfolio,
                ticker,
                qty,
                price,
                note=f"Carteira recomendada {h.house} — {ref_month_start:%m/%Y} ({source_name})",
            )
        result.append(portfolio)

    return result
