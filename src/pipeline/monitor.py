from __future__ import annotations

import csv
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def start_run(conn: sqlite3.Connection, source_system: str) -> str:
    run_id = str(uuid.uuid4())
    conn.execute(
        """
        INSERT INTO pipeline_runs (run_id, source_system, started_at, status)
        VALUES (?, ?, ?, ?)
        """,
        (run_id, source_system, utc_now(), "RUNNING"),
    )
    conn.commit()
    return run_id


def finish_run(
    conn: sqlite3.Connection,
    run_id: str,
    status: str,
    rows_ingested: int,
    rows_valid: int,
    rows_quarantined: int,
    failed_checks: int,
    error_message: str | None = None,
) -> None:
    conn.execute(
        """
        UPDATE pipeline_runs
        SET finished_at = ?,
            status = ?,
            rows_ingested = ?,
            rows_valid = ?,
            rows_quarantined = ?,
            failed_checks = ?,
            error_message = ?
        WHERE run_id = ?
        """,
        (
            utc_now(),
            status,
            rows_ingested,
            rows_valid,
            rows_quarantined,
            failed_checks,
            error_message,
            run_id,
        ),
    )
    conn.commit()


def fetch_latest_run(conn: sqlite3.Connection) -> sqlite3.Row | None:
    return conn.execute(
        """
        SELECT *
        FROM pipeline_runs
        ORDER BY started_at DESC
        LIMIT 1
        """
    ).fetchone()


def fetch_recent_daily_sales(conn: sqlite3.Connection, run_id: str, limit: int = 10) -> list[dict[str, object]]:
    rows = conn.execute(
        """
        SELECT order_date, country, category, total_orders, total_items, gross_revenue, delivered_orders
        FROM mart_daily_sales
        WHERE run_id = ?
        ORDER BY order_date, country, category
        LIMIT ?
        """,
        (run_id, limit),
    ).fetchall()
    return [dict(row) for row in rows]


def export_reports(conn: sqlite3.Connection, reports_dir: Path, run_id: str) -> None:
    reports_dir.mkdir(parents=True, exist_ok=True)
    latest = conn.execute("SELECT * FROM pipeline_runs WHERE run_id = ?", (run_id,)).fetchone()
    checks = conn.execute(
        """
        SELECT check_name, severity, passed, value, threshold, details
        FROM quality_results
        WHERE run_id = ?
        ORDER BY passed ASC, severity ASC, check_name ASC
        """,
        (run_id,),
    ).fetchall()
    mart_rows = fetch_recent_daily_sales(conn, run_id, limit=1000)

    write_markdown_summary(reports_dir / "latest_summary.md", latest, checks, mart_rows)
    write_daily_sales_csv(reports_dir / "daily_sales.csv", mart_rows)


def write_markdown_summary(
    path: Path,
    latest: sqlite3.Row,
    checks: list[sqlite3.Row],
    mart_rows: list[dict[str, object]],
) -> None:
    lines = [
        "# Podsumowanie najnowszego runu pipeline'u",
        "",
        f"- Run ID: `{latest['run_id']}`",
        f"- Status: `{latest['status']}`",
        f"- Start: `{latest['started_at']}`",
        f"- Koniec: `{latest['finished_at']}`",
        f"- Wiersze wczytane: `{latest['rows_ingested']}`",
        f"- Poprawne zamówienia: `{latest['rows_valid']}`",
        f"- Rekordy w kwarantannie: `{latest['rows_quarantined']}`",
        f"- Nieudane kontrole: `{latest['failed_checks']}`",
        "",
        "## Kontrole jakości",
        "",
        "| Kontrola | Ważność | Wynik | Wartość | Próg | Szczegóły |",
        "| --- | --- | --- | ---: | ---: | --- |",
    ]

    for check in checks:
        passed = "tak" if check["passed"] else "nie"
        lines.append(
            f"| {check['check_name']} | {check['severity']} | {passed} | "
            f"{check['value']} | {check['threshold']} | {check['details']} |"
        )

    lines.extend(
        [
            "",
            "## Dzienny mart sprzedażowy",
            "",
            "| Data | Kraj | Kategoria | Zamówienia | Sztuki | Przychód | Dostarczone zamówienia |",
            "| --- | --- | --- | ---: | ---: | ---: | ---: |",
        ]
    )

    for row in mart_rows:
        lines.append(
            f"| {row['order_date']} | {row['country']} | {row['category']} | "
            f"{row['total_orders']} | {row['total_items']} | {row['gross_revenue']:.2f} | "
            f"{row['delivered_orders']} |"
        )

    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_daily_sales_csv(path: Path, rows: list[dict[str, object]]) -> None:
    fieldnames = ["data", "kraj", "kategoria", "zamowienia", "sztuki", "przychod", "dostarczone_zamowienia"]
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(
            [
                {
                    "data": row["order_date"],
                    "kraj": row["country"],
                    "kategoria": row["category"],
                    "zamowienia": row["total_orders"],
                    "sztuki": row["total_items"],
                    "przychod": row["gross_revenue"],
                    "dostarczone_zamowienia": row["delivered_orders"],
                }
                for row in rows
            ]
        )
