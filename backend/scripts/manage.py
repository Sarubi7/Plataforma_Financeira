"""CLI de manutenção do backend.

Uso:
    python -m scripts.manage init-db
    python -m scripts.manage seed-sources
    python -m scripts.manage providers-health
    python -m scripts.manage refresh-macro [--full]
    python -m scripts.manage seed-assets
    python -m scripts.manage refresh-prices [--full] [--tickers PETR4,VALE3]
    python -m scripts.manage clean-phantom-bars  # remove barras com OHLC zerado já gravadas
    python -m scripts.manage refresh-asset-info
    python -m scripts.manage refresh-valuation [--tickers PETR4,VALE3]
    python -m scripts.manage refresh-consensus [--tickers PETR4,VALE3]
    python -m scripts.manage refresh-yahoo-fundamentals  # Dividend Yield de BDR/ETF
    python -m scripts.manage refresh-all
    python -m scripts.manage atualizar-tudo     # universo+mercado+fundamentos+CVM+cap+consenso+DY BDR/ETF
    python -m scripts.manage run-scheduler
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import sys

from app.database import SessionLocal, init_db
from app.providers.registry import get_registry
from app.services.data_sources import ensure_data_sources


def cmd_init_db(_args: argparse.Namespace) -> int:
    init_db()
    print("Tabelas criadas/atualizadas.")
    return 0


def cmd_seed_sources(_args: argparse.Namespace) -> int:
    init_db()
    with SessionLocal() as db:
        n = ensure_data_sources(db)
    print(f"Catálogo de fontes garantido ({n} fontes).")
    return 0


def cmd_providers_health(_args: argparse.Namespace) -> int:
    reg = get_registry()
    rows = []
    for p in reg.all():
        try:
            ok = p.health_check()
        except Exception as exc:  # noqa: BLE001
            ok, err = False, str(exc)
        else:
            err = None
        rows.append({"key": p.key, "healthy": ok, "error": err})
    print(json.dumps(rows, indent=2, ensure_ascii=False))
    return 0 if all(r["healthy"] for r in rows) else 1


def cmd_refresh_macro(args: argparse.Namespace) -> int:
    from app.ingestion.macro import refresh_macro

    init_db()
    with SessionLocal() as db:
        ensure_data_sources(db)
        result = refresh_macro(db, triggered_by="USER", full=args.full)
    print(f"OK: {result.ok}")
    if result.failed:
        print(f"FALHAS: {json.dumps(result.failed, ensure_ascii=False)}")
    print(f"Linhas gravadas: {result.rows}  ·  status: {result.status}")
    return 0 if result.status != "FAILED" else 1


def cmd_seed_assets(_args: argparse.Namespace) -> int:
    from app.services.assets import seed_assets

    init_db()
    with SessionLocal() as db:
        ensure_data_sources(db)
        companies, assets = seed_assets(db)
    print(f"Universo semeado: {assets} ativos, {companies} empresas.")
    return 0


def cmd_build_universe(_args: argparse.Namespace) -> int:
    """Monta o universo completo da B3 (Fundamentus + CSVs curados de ETF/BDR)."""
    from app.services.universe import build_universe

    init_db()
    with SessionLocal() as db:
        ensure_data_sources(db)
        r = build_universe(db)
    print(
        f"Universo: {r.total} ativos ativos  ·  novos: {r.created}  "
        f"reativados: {r.reactivated}  desativados: {r.deactivated}"
    )
    print(f"Por tipo: {json.dumps(r.by_type, ensure_ascii=False)}")
    if r.source_failures:
        print(f"Falhas de fonte: {r.source_failures}")
        return 1
    return 0


def _tickers(args: argparse.Namespace) -> list[str] | None:
    raw = getattr(args, "tickers", None)
    return [t.strip() for t in raw.split(",") if t.strip()] if raw else None


def cmd_refresh_prices(args: argparse.Namespace) -> int:
    from app.ingestion.prices import refresh_prices

    init_db()
    with SessionLocal() as db:
        ensure_data_sources(db)
        r = refresh_prices(db, _tickers(args), full=args.full, triggered_by="USER")
    print(
        f"Ativos: {r.assets}  barras: {r.bars_written}  cotações: {r.quotes_updated}  "
        f"flags QA: {r.quality_flags}  barras fantasma rejeitadas: {r.bars_rejected}  "
        f"status: {r.status}"
    )
    if r.failed:
        print(f"Falhas: {r.failed}")
    return 0 if r.status != "FAILED" else 1


def cmd_refresh_fundamentals(args: argparse.Namespace) -> int:
    from app.ingestion.fundamentals import refresh_fundamentals

    init_db()
    with SessionLocal() as db:
        ensure_data_sources(db)
        r = refresh_fundamentals(
            db, _tickers(args), triggered_by="USER", with_detail=not args.no_detail
        )
    print(
        f"Ativos: {r.assets}  atualizados: {r.updated}  (via detalhes: {r.from_detail})  "
        f"sem dado: {len(r.missing)}  status: {r.status}"
    )
    if r.missing:
        print(f"Sem dado: {r.missing}")
    if r.failed:
        print(f"Falhas: {r.failed}")
    return 0 if r.status != "FAILED" else 1


def cmd_clean_phantom_bars(_args: argparse.Namespace) -> int:
    """Apaga barras fantasma (OHLC zerado, só fechamento) já gravadas no
    histórico de preços — resíduo de um bug na ingestão (ver Fase 22)."""
    from app.ingestion.prices import purge_phantom_bars

    init_db()
    with SessionLocal() as db:
        r = purge_phantom_bars(db)
    print(f"Barras fantasma apagadas: {r.deleted}  preço atual recalculado em: {r.relatested} ativos")
    return 0


def cmd_refresh_fii(_args: argparse.Namespace) -> int:
    from app.ingestion.fii_fundamentals import refresh_fii_fundamentals

    init_db()
    with SessionLocal() as db:
        ensure_data_sources(db)
        r = refresh_fii_fundamentals(db, triggered_by="USER")
    print(
        f"FIIs: {r.assets}  atualizados: {r.updated}  sem dado: {len(r.missing)}  "
        f"status: {r.status}"
    )
    return 0 if r.status != "FAILED" else 1


def cmd_refresh_yahoo_fundamentals(_args: argparse.Namespace) -> int:
    from app.ingestion.yahoo_fundamentals import refresh_bdr_etf_dividend_yield

    init_db()
    with SessionLocal() as db:
        ensure_data_sources(db)
        r = refresh_bdr_etf_dividend_yield(db, triggered_by="USER")
    print(
        f"BDR/ETF: {r.assets}  atualizados: {r.updated}  sem dado: {len(r.missing)}  "
        f"status: {r.status}"
    )
    return 0 if r.status != "FAILED" else 1


def cmd_refresh_cvm(args: argparse.Namespace) -> int:
    from app.ingestion.cvm_fundamentals import refresh_cvm_fundamentals

    init_db()
    with SessionLocal() as db:
        ensure_data_sources(db)
        r = refresh_cvm_fundamentals(db, _tickers(args), triggered_by="USER")
    print(
        f"Empresas: {r.companies}  resolvidas: {r.resolved}  calculadas: {r.computed}  "
        f"cross-check flags: {r.crosscheck_flags}  status: {r.status}"
    )
    if r.unresolved:
        print(f"CD_CVM não resolvido: {r.unresolved}")
    if r.no_data:
        print(f"Sem DFP utilizável: {r.no_data}")
    return 0 if r.status != "FAILED" else 1


def cmd_refresh_valuation(args: argparse.Namespace) -> int:
    from app.ingestion.valuation import refresh_valuation

    init_db()
    with SessionLocal() as db:
        ensure_data_sources(db)
        r = refresh_valuation(db, _tickers(args), triggered_by="USER")
    print(
        f"Ativos: {r.assets}  calculados: {r.computed}  sem dado: {len(r.missing)}  "
        f"status: {r.status}"
    )
    if r.missing:
        print(f"Sem dado: {r.missing}")
    return 0 if r.status != "FAILED" else 1


def cmd_refresh_consensus(args: argparse.Namespace) -> int:
    from app.ingestion.consensus import refresh_consensus

    init_db()
    with SessionLocal() as db:
        ensure_data_sources(db)
        r = refresh_consensus(db, _tickers(args), triggered_by="USER")
    print(
        f"Ativos: {r.assets}  calculados: {r.computed}  sem dado: {len(r.missing)}  "
        f"status: {r.status}"
    )
    if r.missing:
        print(f"Sem dado: {r.missing}")
    return 0 if r.status != "FAILED" else 1


def cmd_refresh_asset_info(args: argparse.Namespace) -> int:
    from app.ingestion.prices import refresh_asset_info

    init_db()
    with SessionLocal() as db:
        ensure_data_sources(db)
        r = refresh_asset_info(db, _tickers(args), triggered_by="USER")
    print(f"Ativos: {r.assets}  atualizados: {r.quotes_updated}  status: {r.status}")
    if r.failed:
        print(f"Falhas: {r.failed}")
    return 0 if r.status != "FAILED" else 1


def cmd_refresh_all(_args: argparse.Namespace) -> int:
    from app.ingestion.refresh import refresh_all

    init_db()
    with SessionLocal() as db:
        ensure_data_sources(db)
        s = refresh_all(db, triggered_by="USER")
    print(json.dumps(dataclasses.asdict(s), ensure_ascii=False, indent=2))
    print(f"status: {s.status}")
    return 0 if s.status != "FAILED" else 1


def cmd_run_scheduler(_args: argparse.Namespace) -> int:
    from app.ingestion.scheduler import main as scheduler_main

    scheduler_main()
    return 0


def cmd_atualizar_tudo(_args: argparse.Namespace) -> int:
    """Atualização completa e sob demanda: universo, mercado, fundamentos, CVM,
    market cap, valor justo, consenso e dividend yield de BDR/ETF — nessa ordem.
    Pensado para rodar standalone (sem precisar do backend no ar), ex.: via um
    atalho de duplo clique. Pode levar ~25-35 min."""
    import time

    from app.ingestion.cvm_fundamentals import refresh_cvm_fundamentals
    from app.ingestion.fundamentals import refresh_fundamentals
    from app.ingestion.prices import refresh_asset_info
    from app.ingestion.refresh import refresh_all
    from app.ingestion.valuation import refresh_valuation
    from app.services.universe import build_universe

    init_db()
    t0 = time.monotonic()

    def _step(label: str) -> None:
        print(f"\n[{time.monotonic() - t0:6.0f}s] {label}")

    failed = False
    with SessionLocal() as db:
        ensure_data_sources(db)

        _step("1/9 universo (Fundamentus + ETF/BDR)…")
        uni = build_universe(db)
        print(f"  {uni.total} ativos ativos (+{uni.created} novos, -{uni.deactivated})")
        if uni.source_failures:
            print(f"  falhas: {uni.source_failures}")
            failed = True

        _step("2/9 mercado (macro + índices + preços + FII)…")
        s = refresh_all(db, triggered_by="USER")
        print(f"  status {s.status} — {s.rows} linhas; preços falharam: {s.price_failed}")
        if s.status == "FAILED":
            failed = True

        _step("3/9 fundamentos (Fundamentus, indicadores + nome/setor)…")
        f = refresh_fundamentals(db, triggered_by="USER")
        print(f"  status {f.status} — {f.updated} atualizados, {len(f.missing)} sem dado")
        if f.status == "FAILED":
            failed = True

        _step("4/9 CVM (cálculo próprio, Camada 1)…")
        cvm = refresh_cvm_fundamentals(db, triggered_by="USER")
        print(f"  status {cvm.status} — {cvm.computed} calculadas")
        if cvm.status == "FAILED":
            failed = True

        _step("5/9 market cap + faixa 52 semanas…")
        info = refresh_asset_info(db, triggered_by="USER")
        print(f"  status {info.status} — {info.quotes_updated} atualizados")
        if info.status == "FAILED":
            failed = True

        _step("6/9 valor justo (Graham, DCF, múltiplos, margem de segurança)…")
        val = refresh_valuation(db, triggered_by="USER")
        print(f"  status {val.status} — {val.computed} calculados, {len(val.missing)} sem dado")
        if val.status == "FAILED":
            failed = True

        _step("7/9 consenso de mercado (preço-alvo e recomendações, Yahoo Finance)…")
        from app.ingestion.consensus import refresh_consensus

        cons = refresh_consensus(db, triggered_by="USER")
        print(f"  status {cons.status} — {cons.computed} calculados, {len(cons.missing)} sem dado")
        if cons.status == "FAILED":
            failed = True

        _step("8/9 dividend yield de BDR/ETF (Yahoo Finance)…")
        from app.ingestion.yahoo_fundamentals import refresh_bdr_etf_dividend_yield

        yf_fund = refresh_bdr_etf_dividend_yield(db, triggered_by="USER")
        print(
            f"  status {yf_fund.status} — {yf_fund.updated} atualizados, "
            f"{len(yf_fund.missing)} sem dado"
        )
        if yf_fund.status == "FAILED":
            failed = True

        _step("9/9 carteira quantitativa ótima (rebalanceia a carteira-referência)…")
        from app.services.model_portfolio_history import sync_optimal_benchmark

        try:
            _portfolio, result = sync_optimal_benchmark(db)
            print(
                "  sem dados suficientes"
                if not result.data_ok
                else f"  {result.as_of}, {result.n_holdings} ativos, "
                f"{result.lookback_days} pregões de histórico"
            )
        except Exception as exc:  # noqa: BLE001
            print(f"  falhou: {exc}")

    tail = " (com falhas parciais)" if failed else ""
    _step(f"concluído em {time.monotonic() - t0:.0f}s{tail}")
    return 1 if failed else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="manage")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("init-db")
    sub.add_parser("seed-sources")
    sub.add_parser("seed-assets")
    sub.add_parser("build-universe")
    sub.add_parser("providers-health")
    p_macro = sub.add_parser("refresh-macro")
    p_macro.add_argument("--full", action="store_true", help="Recarrega a série inteira")
    p_prices = sub.add_parser("refresh-prices")
    p_prices.add_argument("--full", action="store_true", help="Recarrega o histórico inteiro")
    p_prices.add_argument("--tickers", help="Lista separada por vírgula")
    p_info = sub.add_parser("refresh-asset-info")
    p_info.add_argument("--tickers", help="Lista separada por vírgula")
    p_fund = sub.add_parser("refresh-fundamentals")
    p_fund.add_argument("--tickers", help="Lista separada por vírgula")
    p_fund.add_argument("--no-detail", action="store_true", help="Só resultado.php (rápido)")
    sub.add_parser("refresh-fii")
    sub.add_parser("clean-phantom-bars")
    p_cvm = sub.add_parser("refresh-cvm")
    p_cvm.add_argument("--tickers", help="Lista separada por vírgula")
    p_val = sub.add_parser("refresh-valuation")
    p_val.add_argument("--tickers", help="Lista separada por vírgula")
    p_cons = sub.add_parser("refresh-consensus")
    p_cons.add_argument("--tickers", help="Lista separada por vírgula")
    sub.add_parser("refresh-yahoo-fundamentals")
    sub.add_parser("refresh-all")
    sub.add_parser("atualizar-tudo")
    sub.add_parser("run-scheduler")

    args = parser.parse_args(argv)
    handlers = {
        "init-db": cmd_init_db,
        "seed-sources": cmd_seed_sources,
        "seed-assets": cmd_seed_assets,
        "build-universe": cmd_build_universe,
        "providers-health": cmd_providers_health,
        "refresh-macro": cmd_refresh_macro,
        "refresh-prices": cmd_refresh_prices,
        "refresh-asset-info": cmd_refresh_asset_info,
        "refresh-fundamentals": cmd_refresh_fundamentals,
        "refresh-fii": cmd_refresh_fii,
        "clean-phantom-bars": cmd_clean_phantom_bars,
        "refresh-cvm": cmd_refresh_cvm,
        "refresh-valuation": cmd_refresh_valuation,
        "refresh-consensus": cmd_refresh_consensus,
        "refresh-yahoo-fundamentals": cmd_refresh_yahoo_fundamentals,
        "refresh-all": cmd_refresh_all,
        "atualizar-tudo": cmd_atualizar_tudo,
        "run-scheduler": cmd_run_scheduler,
    }
    return handlers[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
