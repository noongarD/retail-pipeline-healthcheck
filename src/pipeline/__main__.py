from __future__ import annotations

import argparse
import sqlite3
from pathlib import Path

from pipeline.config import PipelineConfig
from pipeline.db import managed_connection
from pipeline.monitor import fetch_latest_run, fetch_recent_daily_sales
from pipeline.runner import run_pipeline


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="retail-pipeline",
        description="Uruchamianie i podgląd prostego pipeline'u danych retail.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    run_parser = subparsers.add_parser("run", help="Uruchom ingest, kontrole jakości, transformacje i raporty.")
    run_parser.add_argument("--raw-dir", type=Path, default=None, help="Katalog z plikami customers.csv, products.csv i orders.csv.")
    run_parser.add_argument("--db", type=Path, default=None, help="Ścieżka do lokalnej bazy SQLite.")
    run_parser.add_argument("--reports-dir", type=Path, default=None, help="Katalog na wygenerowane raporty.")
    run_parser.add_argument("--fail-on-quality", action="store_true", help="Zakończ run statusem FAILED, gdy kontrole jakości nie przejdą.")

    report_parser = subparsers.add_parser("report", help="Pokaż podsumowanie najnowszego runu.")
    report_parser.add_argument("--db", type=Path, default=None, help="Ścieżka do lokalnej bazy SQLite.")
    report_parser.add_argument("--limit", type=int, default=10, help="Maksymalna liczba wierszy martu do wyświetlenia.")

    return parser


def config_from_args(args: argparse.Namespace) -> PipelineConfig:
    config = PipelineConfig.default()
    return config.with_overrides(
        raw_dir=getattr(args, "raw_dir", None),
        warehouse_path=getattr(args, "db", None),
        reports_dir=getattr(args, "reports_dir", None),
    )


def print_report(db_path: Path, limit: int) -> None:
    try:
        with managed_connection(db_path) as conn:
            latest = fetch_latest_run(conn)
            if latest is None:
                print("Nie znaleziono żadnego runu. Najpierw uruchom `retail-pipeline run`.")
                return

            print("Najnowszy run pipeline'u")
            print(f"  run_id:           {latest['run_id']}")
            print(f"  status:           {latest['status']}")
            print(f"  started_at:       {latest['started_at']}")
            print(f"  finished_at:      {latest['finished_at']}")
            print(f"  rows_ingested:    {latest['rows_ingested']}")
            print(f"  rows_valid:       {latest['rows_valid']}")
            print(f"  rows_quarantined: {latest['rows_quarantined']}")
            print(f"  failed_checks:    {latest['failed_checks']}")

            rows = fetch_recent_daily_sales(conn, latest["run_id"], limit=limit)
            if not rows:
                print("\nNie znaleziono wierszy martu dla najnowszego runu.")
                return

            print("\nDzienny mart sprzedażowy")
            for row in rows:
                print(
                    "  {order_date} | {country:<8} | {category:<11} | "
                    "zamówienia={total_orders:<2} sztuki={total_items:<2} przychód={gross_revenue:.2f}".format(**row)
                )
    except sqlite3.OperationalError as exc:
        print(f"Nie udało się odczytać warehouse: {exc}")


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    config = config_from_args(args)

    if args.command == "run":
        result = run_pipeline(config, fail_on_quality=args.fail_on_quality)
        print(f"Run zakończony statusem: {result.status}")
        print(f"Run ID: {result.run_id}")
        print(f"Wiersze wczytane: {result.rows_ingested}")
        print(f"Poprawne zamówienia: {result.rows_valid}")
        print(f"Rekordy w kwarantannie: {result.rows_quarantined}")
        print(f"Nieudane kontrole: {result.failed_checks}")
        print(f"Raport: {config.reports_dir / 'latest_summary.md'}")
        return 1 if result.status == "FAILED" else 0

    if args.command == "report":
        print_report(config.warehouse_path, args.limit)
        return 0

    parser.error("Nieznana komenda")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
