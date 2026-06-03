from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from pipeline.monitor import utc_now


@dataclass(frozen=True)
class QualityCheckResult:
    check_name: str
    severity: str
    passed: bool
    value: int
    threshold: int
    details: str


def run_quality_checks(conn: sqlite3.Connection, run_id: str) -> list[QualityCheckResult]:
    results = [
        _source_orders_not_empty(conn),
        _duplicate_order_ids(conn),
        _missing_required_fields(conn),
        _invalid_references(conn),
        _invalid_quantities(conn),
        _invalid_statuses(conn),
    ]

    created_at = utc_now()
    conn.executemany(
        """
        INSERT INTO quality_results (
            run_id, check_name, severity, passed, value, threshold, details, created_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (
                run_id,
                result.check_name,
                result.severity,
                int(result.passed),
                result.value,
                result.threshold,
                result.details,
                created_at,
            )
            for result in results
        ],
    )
    conn.commit()
    return results


def count_failed_checks(results: list[QualityCheckResult]) -> int:
    return sum(1 for result in results if not result.passed)


def _scalar(conn: sqlite3.Connection, sql: str) -> int:
    return int(conn.execute(sql).fetchone()[0])


def _source_orders_not_empty(conn: sqlite3.Connection) -> QualityCheckResult:
    value = _scalar(conn, "SELECT COUNT(*) FROM raw_orders")
    return QualityCheckResult(
        check_name="source_orders_not_empty",
        severity="critical",
        passed=value > 0,
        value=value,
        threshold=1,
        details="raw_orders powinno zawierać przynajmniej jeden wiersz",
    )


def _duplicate_order_ids(conn: sqlite3.Connection) -> QualityCheckResult:
    value = _scalar(
        conn,
        """
        SELECT COUNT(*)
        FROM (
            SELECT order_id
            FROM raw_orders
            GROUP BY order_id
            HAVING COUNT(*) > 1
        )
        """,
    )
    return QualityCheckResult(
        check_name="duplicate_order_ids",
        severity="warning",
        passed=value == 0,
        value=value,
        threshold=0,
        details="order_id powinno być unikalne w każdej paczce danych",
    )


def _missing_required_fields(conn: sqlite3.Connection) -> QualityCheckResult:
    value = _scalar(
        conn,
        """
        SELECT COUNT(*)
        FROM raw_orders
        WHERE TRIM(COALESCE(order_id, '')) = ''
           OR TRIM(COALESCE(customer_id, '')) = ''
           OR TRIM(COALESCE(product_id, '')) = ''
           OR TRIM(COALESCE(order_timestamp, '')) = ''
        """,
    )
    return QualityCheckResult(
        check_name="missing_required_order_fields",
        severity="critical",
        passed=value == 0,
        value=value,
        threshold=0,
        details="order_id, customer_id, product_id i order_timestamp są wymagane",
    )


def _invalid_references(conn: sqlite3.Connection) -> QualityCheckResult:
    value = _scalar(
        conn,
        """
        SELECT COUNT(*)
        FROM raw_orders AS o
        LEFT JOIN raw_customers AS c
            ON o.customer_id = c.customer_id
        LEFT JOIN raw_products AS p
            ON o.product_id = p.product_id
        WHERE c.customer_id IS NULL
           OR p.product_id IS NULL
        """,
    )
    return QualityCheckResult(
        check_name="invalid_customer_or_product_reference",
        severity="critical",
        passed=value == 0,
        value=value,
        threshold=0,
        details="każde zamówienie powinno wskazywać istniejącego klienta i produkt",
    )


def _invalid_quantities(conn: sqlite3.Connection) -> QualityCheckResult:
    value = _scalar(
        conn,
        """
        SELECT COUNT(*)
        FROM raw_orders
        WHERE CAST(quantity AS INTEGER) <= 0
           OR TRIM(COALESCE(quantity, '')) = ''
        """,
    )
    return QualityCheckResult(
        check_name="invalid_order_quantity",
        severity="critical",
        passed=value == 0,
        value=value,
        threshold=0,
        details="quantity powinno być dodatnią liczbą całkowitą",
    )


def _invalid_statuses(conn: sqlite3.Connection) -> QualityCheckResult:
    value = _scalar(
        conn,
        """
        SELECT COUNT(*)
        FROM raw_orders
        WHERE LOWER(status) NOT IN ('delivered', 'returned', 'cancelled', 'processing')
           OR TRIM(COALESCE(status, '')) = ''
        """,
    )
    return QualityCheckResult(
        check_name="invalid_order_status",
        severity="warning",
        passed=value == 0,
        value=value,
        threshold=0,
        details="status powinien należeć do słownika: delivered, returned, cancelled lub processing",
    )
