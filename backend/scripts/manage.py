"""CLI de manutenção do backend.

Uso:
    python -m scripts.manage init-db
    python -m scripts.manage seed-sources
    python -m scripts.manage providers-health
    python -m scripts.manage refresh-macro [--full]
    python -m scripts.manage run-scheduler
"""

from __future__ import annotations

import argparse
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


def cmd_run_scheduler(_args: argparse.Namespace) -> int:
    from app.ingestion.scheduler import main as scheduler_main

    scheduler_main()
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="manage")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("init-db")
    sub.add_parser("seed-sources")
    sub.add_parser("providers-health")
    p_refresh = sub.add_parser("refresh-macro")
    p_refresh.add_argument("--full", action="store_true", help="Recarrega a série inteira")
    sub.add_parser("run-scheduler")

    args = parser.parse_args(argv)
    handlers = {
        "init-db": cmd_init_db,
        "seed-sources": cmd_seed_sources,
        "providers-health": cmd_providers_health,
        "refresh-macro": cmd_refresh_macro,
        "run-scheduler": cmd_run_scheduler,
    }
    return handlers[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
