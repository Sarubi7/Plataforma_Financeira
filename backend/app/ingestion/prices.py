"""Ingestão de preços do universo de ativos via Yahoo Finance.

- ``refresh_prices``: OHLCV diário -> asset_price_history (append-only) + snapshot
  em asset_price_latest. Incremental por padrão; ``full=True`` recarrega tudo.
- ``refresh_asset_info``: market cap e ações em circulação (mais lento, por
  símbolo). Roda no seed e semanalmente, não no botão "Atualizar".
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Asset, AssetPriceHistory, AssetPriceLatest
from app.models.base import utcnow
from app.models.logs import DataQualityIssue, DataUpdateLog
from app.providers.base import OHLCVBar, PriceHistory, ProviderError
from app.providers.registry import get_registry
from app.providers.yahoo import YahooFinanceProvider
from app.services.data_sources import source_id_by_key

_BATCH = 15  # símbolos por requisição yf.download (lotes grandes perdem símbolos)
_OUTLIER_MOVE = 0.5  # variação diária > 50% sem evento -> data quality
_OUTLIER_WINDOW_DAYS = 120  # só flaga outliers recentes (histórico antigo tem splits)


@dataclass(slots=True)
class PriceRefreshResult:
    assets: int = 0
    bars_written: int = 0
    quotes_updated: int = 0
    failed: list[str] = field(default_factory=list)
    quality_flags: int = 0
    bars_rejected: int = 0

    @property
    def status(self) -> str:
        if not self.failed:
            return "SUCCESS"
        return "PARTIAL" if self.quotes_updated else "FAILED"


def _chunks(seq: list, n: int):
    for i in range(0, len(seq), n):
        yield seq[i : i + n]


def _active_assets(db: Session, tickers: list[str] | None) -> list[Asset]:
    stmt = select(Asset).where(Asset.is_active.is_(True), Asset.yahoo_symbol.is_not(None))
    if tickers:
        stmt = stmt.where(Asset.ticker.in_([t.upper() for t in tickers]))
    return list(db.scalars(stmt))


def _last_history_date(db: Session, asset_id: int) -> date | None:
    return db.scalar(
        select(func.max(AssetPriceHistory.date)).where(AssetPriceHistory.asset_id == asset_id)
    )


def refresh_prices(
    db: Session,
    tickers: list[str] | None = None,
    *,
    full: bool = False,
    triggered_by: str = "SCHEDULE",
) -> PriceRefreshResult:
    registry = get_registry()
    provider = registry.primary("market")
    result = PriceRefreshResult()
    if not isinstance(provider, YahooFinanceProvider):
        return result  # sem provider de mercado -> nada a fazer

    source_id = source_id_by_key(db, provider.key)
    assets = _active_assets(db, tickers)
    result.assets = len(assets)
    if not assets:
        return result

    by_symbol: dict[str, Asset] = {a.yahoo_symbol: a for a in assets}

    log = DataUpdateLog(
        source_id=source_id,
        source_key=provider.key,
        entity="prices",
        scope="all" if not tickers else ",".join(sorted(t.upper() for t in tickers))[:120],
        triggered_by=triggered_by,
    )
    db.add(log)
    db.commit()

    # janela: menor "última data" entre os ativos do lote. Se algum ativo do lote
    # nunca teve preço, busca o histórico inteiro para o lote.
    for group in _chunks(list(by_symbol), _BATCH):
        start: date | None = None
        if not full:
            dates = [_last_history_date(db, by_symbol[s].id) for s in group]
            if all(d is not None for d in dates):
                start = min(d for d in dates if d is not None) - timedelta(days=5)
        try:
            histories = provider.get_history_batch(group, start=start)
        except ProviderError as exc:
            result.failed.extend(group)
            db.rollback()
            log = db.merge(log)
            log.error_text = (log.error_text or "")[:800] + f" | {exc}"
            db.commit()
            continue

        # Yahoo às vezes omite símbolos de um lote — tenta uma vez mais, individualmente.
        for symbol in group:
            if symbol in histories:
                continue
            try:
                one = provider.get_history(symbol, start=start)
                histories[symbol] = one
            except ProviderError:
                result.failed.append(symbol)

        for symbol, raw_hist in histories.items():
            asset = by_symbol[symbol]
            hist, rejected = _drop_phantom_bars(db, asset, raw_hist)
            result.bars_rejected += rejected
            written = _write_price_history(db, asset.id, hist, source_id)
            result.bars_written += written
            result.quality_flags += _flag_price_outliers(db, asset, hist)
            db.flush()
            if _update_latest(db, asset, hist, source_id, provider.key):
                result.quotes_updated += 1
        db.commit()

    log = db.merge(log)
    log.status = result.status
    log.rows_affected = result.bars_written
    log.finished_at = utcnow()
    db.commit()
    return result


def _is_phantom_bar(bar) -> bool:
    """Yahoo às vezes serve um dia com o fechamento preenchido mas abertura,
    máxima, mínima e volume todos zerados/ausentes — um pregão real nunca tem
    essa combinação. Provavelmente uma cotação ainda não finalizada pela fonte;
    tratamos como "sem dado nesse dia" em vez de gravar permanentemente."""
    return bool(bar.close) and not (bar.open or bar.high or bar.low or bar.volume)


def _drop_phantom_bars(db: Session, asset: Asset, hist: PriceHistory) -> tuple[PriceHistory, int]:
    good = [b for b in hist.bars if not _is_phantom_bar(b)]
    rejected = len(hist.bars) - len(good)
    for bar in hist.bars:
        if _is_phantom_bar(bar):
            db.add(
                DataQualityIssue(
                    entity="asset_price",
                    entity_ref=f"{asset.ticker}@{bar.bar_date.isoformat()}",
                    issue_type="INVALID_VALUE",
                    severity="LOW",
                    details={"close": bar.close, "reason": "OHLC zerado, só fechamento"},
                )
            )
    return replace(hist, bars=good), rejected


def _write_price_history(db: Session, asset_id: int, hist, source_id: int | None) -> int:
    existing = set(
        db.scalars(
            select(AssetPriceHistory.date).where(AssetPriceHistory.asset_id == asset_id)
        )
    )
    written = 0
    for bar in hist.bars:
        if bar.bar_date in existing:
            continue
        db.add(
            AssetPriceHistory(
                asset_id=asset_id,
                date=bar.bar_date,
                open=bar.open,
                high=bar.high,
                low=bar.low,
                close=bar.close,
                adj_close=bar.adj_close,
                volume=bar.volume,
                source_id=source_id,
                fetched_at=hist.fetched_at,
            )
        )
        written += 1
    return written


def _flag_price_outliers(db: Session, asset: Asset, hist) -> int:
    flags = 0
    cutoff = date.today() - timedelta(days=_OUTLIER_WINDOW_DAYS)
    known = set(
        db.scalars(
            select(DataQualityIssue.entity_ref).where(
                DataQualityIssue.entity == "asset_price",
                DataQualityIssue.entity_ref.like(f"{asset.ticker}@%"),
            )
        )
    )
    bars = hist.bars
    for prev, cur in zip(bars, bars[1:], strict=False):
        if cur.bar_date < cutoff:  # histórico antigo tem splits/redenominação
            continue
        if not prev.close or not cur.close:
            continue
        ref = f"{asset.ticker}@{cur.bar_date.isoformat()}"
        if ref in known:
            continue
        move = abs(cur.close / prev.close - 1)
        if move > _OUTLIER_MOVE:
            known.add(ref)
            db.add(
                DataQualityIssue(
                    entity="asset_price",
                    entity_ref=ref,
                    issue_type="OUTLIER",
                    severity="MEDIUM",
                    details={
                        "move_pct": round(move * 100, 1),
                        "prev": prev.close,
                        "cur": cur.close,
                    },
                )
            )
            flags += 1
    return flags


def _update_latest(db: Session, asset: Asset, hist, source_id: int | None, source_key: str) -> bool:
    bars = hist.bars
    if not bars:
        return False
    last = bars[-1]

    # Fechamento anterior e faixa de 52 semanas vêm do histórico persistido,
    # não só das barras recém-buscadas (que numa atualização incremental são poucas).
    recent = list(
        db.scalars(
            select(AssetPriceHistory)
            .where(AssetPriceHistory.asset_id == asset.id)
            .order_by(AssetPriceHistory.date.desc())
            .limit(252)
        )
    )
    prev_close = next((r.close for r in recent if r.date < last.bar_date and r.close), None)
    change_abs = change_pct = None
    if prev_close and last.close is not None:
        change_abs = last.close - prev_close
        change_pct = (last.close / prev_close - 1) * 100
    window = [r.close for r in recent if r.close is not None] or [last.close]

    row = db.get(AssetPriceLatest, asset.id)
    if row is None:
        row = AssetPriceLatest(asset_id=asset.id)
        db.add(row)
    row.ref_date = last.bar_date
    row.price = last.close
    row.change_abs = change_abs
    row.change_pct = change_pct
    row.volume = last.volume
    row.day_high = last.high
    row.day_low = last.low
    row.week52_high = max(window)
    row.week52_low = min(window)
    row.source_id = source_id
    row.source_key = source_key
    row.fetched_at = hist.fetched_at
    row.stale = False
    return True


def refresh_asset_info(
    db: Session, tickers: list[str] | None = None, *, triggered_by: str = "SCHEDULE"
) -> PriceRefreshResult:
    """Market cap + ações em circulação (por símbolo; mais lento)."""
    provider = get_registry().primary("market")
    result = PriceRefreshResult()
    if not isinstance(provider, YahooFinanceProvider):
        return result
    source_id = source_id_by_key(db, provider.key)
    assets = _active_assets(db, tickers)
    result.assets = len(assets)

    log = DataUpdateLog(
        source_id=source_id, source_key=provider.key, entity="asset_info",
        scope="all", triggered_by=triggered_by,
    )
    db.add(log)
    db.commit()

    for asset in assets:
        try:
            info = provider.get_asset_info(asset.yahoo_symbol)
        except Exception:  # noqa: BLE001 — um símbolo problemático não derruba o lote
            result.failed.append(asset.ticker)
            continue
        row = db.get(AssetPriceLatest, asset.id)
        if row is None:
            row = AssetPriceLatest(
                asset_id=asset.id, ref_date=info.fetched_at.date(), fetched_at=info.fetched_at
            )
            db.add(row)
        row.market_cap = info.market_cap
        row.shares_outstanding = info.shares_outstanding
        row.market_cap_source_key = provider.key
        row.market_cap_fetched_at = info.fetched_at
        if info.week52_high and not row.week52_high:
            row.week52_high = info.week52_high
        if info.week52_low and not row.week52_low:
            row.week52_low = info.week52_low
        result.quotes_updated += 1
    db.commit()

    log = db.merge(log)
    log.status = result.status
    log.rows_affected = result.quotes_updated
    log.finished_at = utcnow()
    db.commit()
    return result


@dataclass(slots=True)
class PhantomCleanupResult:
    deleted: int = 0
    relatested: int = 0


def purge_phantom_bars(db: Session) -> PhantomCleanupResult:
    """Remove barras fantasma (OHLC zerado, só fechamento — ver ``_is_phantom_bar``)
    já gravadas no histórico antes da correção que passou a rejeitá-las na
    ingestão. Para os ativos cujo ``asset_price_latest`` ainda apontava para uma
    dessas barras, recalcula a partir da última barra boa remanescente."""
    result = PhantomCleanupResult()

    phantom = list(
        db.scalars(
            select(AssetPriceHistory).where(
                AssetPriceHistory.open == 0, AssetPriceHistory.high == 0,
                AssetPriceHistory.low == 0, AssetPriceHistory.volume == 0,
                AssetPriceHistory.close > 0,
            )
        )
    )
    if not phantom:
        return result

    phantom_dates: dict[int, set] = {}
    for row in phantom:
        phantom_dates.setdefault(row.asset_id, set()).add(row.date)

    pinned_asset_ids = {
        latest.asset_id
        for latest in db.scalars(
            select(AssetPriceLatest).where(AssetPriceLatest.asset_id.in_(phantom_dates))
        )
        if latest.ref_date in phantom_dates.get(latest.asset_id, set())
    }

    for row in phantom:
        db.delete(row)
    result.deleted = len(phantom)
    db.flush()

    for asset_id in pinned_asset_ids:
        asset = db.get(Asset, asset_id)
        last = db.scalar(
            select(AssetPriceHistory)
            .where(AssetPriceHistory.asset_id == asset_id)
            .order_by(AssetPriceHistory.date.desc())
            .limit(1)
        )
        if asset is None or last is None:
            continue
        bar = OHLCVBar(
            last.date, last.open, last.high, last.low, last.close, last.adj_close, last.volume
        )
        hist = PriceHistory(
            symbol=asset.yahoo_symbol or asset.ticker, bars=[bar],
            source_key="yahoo_finance", fetched_at=last.fetched_at,
        )
        if _update_latest(db, asset, hist, last.source_id, "yahoo_finance"):
            result.relatested += 1

    db.commit()
    return result
