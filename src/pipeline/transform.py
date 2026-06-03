from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path

from pipeline.db import read_sql
from pipeline.monitor import utc_now


@dataclass(frozen=True)
class TransformationStats:
    rows_valid: int
    rows_quarantined: int
    mart_rows: int


def run_transformations(conn: sqlite3.Connection, run_id: str, sql_dir: Path) -> TransformationStats:
    _clear_current_run_outputs(conn, run_id)
    _quarantine_bad_orders(conn, run_id)
    _insert_fact_orders(conn, run_id)
    _insert_daily_sales_mart(conn, run_id, sql_dir)
    conn.commit()

    rows_valid = _count(conn, "fact_orders", run_id)
    rows_quarantined = _count(conn, "quarantined_orders", run_id)
    mart_rows = _count(conn, "mart_daily_sales", run_id)
    return TransformationStats(rows_valid=rows_valid, rows_quarantined=rows_quarantined, mart_rows=mart_rows)


def _clear_current_run_outputs(conn: sqlite3.Connection, run_id: str) -> None:
    for table_name in ["quarantined_orders", "fact_orders", "mart_daily_sales"]:
        conn.execute(f"DELETE FROM {table_name} WHERE run_id = ?", (run_id,))


def _quarantine_bad_orders(conn: sqlite3.Connection, run_id: str) -> None:
    created_at = utc_now()

    _insert_quarantine_reason(
        conn,
        run_id,
        "DUPLICATE_ORDER_ID",
        created_at,
        """
        o.order_id IN (
            SELECT order_id
            FROM raw_orders
            GROUP BY order_id
            HAVING COUNT(*) > 1
        )
        """,
    )
    _insert_quarantine_reason(
        conn,
        run_id,
        "MISSING_REQUIRED_FIELD",
        created_at,
        """
        TRIM(COALESCE(o.order_id, '')) = ''
        OR TRIM(COALESCE(o.customer_id, '')) = ''
        OR TRIM(COALESCE(o.product_id, '')) = ''
        OR TRIM(COALESCE(o.order_timestamp, '')) = ''
        """,
    )
    _insert_quarantine_reason(
        conn,
        run_id,
        "INVALID_QUANTITY",
        created_at,
        """
        CAST(o.quantity AS INTEGER) <= 0
        OR TRIM(COALESCE(o.quantity, '')) = ''
        """,
    )
    _insert_unknown_customer_records(conn, run_id, created_at)
    _insert_unknown_product_records(conn, run_id, created_at)
    _insert_quarantine_reason(
        conn,
        run_id,
        "INVALID_STATUS",
        created_at,
        """
        LOWER(o.status) NOT IN ('delivered', 'returned', 'cancelled', 'processing')
        OR TRIM(COALESCE(o.status, '')) = ''
        """,
    )


def _insert_quarantine_reason(
    conn: sqlite3.Connection,
    run_id: str,
    reason: str,
    created_at: str,
    where_clause: str,
) -> None:
    conn.execute(
        f"""
        INSERT INTO quarantined_orders (
            run_id, order_id, reason, customer_id, product_id, order_timestamp,
            quantity, unit_price, status, created_at
        )
        SELECT
            :run_id,
            o.order_id,
            :reason,
            o.customer_id,
            o.product_id,
            o.order_timestamp,
            o.quantity,
            o.unit_price,
            o.status,
            :created_at
        FROM raw_orders AS o
        WHERE {where_clause}
        """,
        {"run_id": run_id, "reason": reason, "created_at": created_at},
    )


def _insert_unknown_customer_records(conn: sqlite3.Connection, run_id: str, created_at: str) -> None:
    conn.execute(
        """
        INSERT INTO quarantined_orders (
            run_id, order_id, reason, customer_id, product_id, order_timestamp,
            quantity, unit_price, status, created_at
        )
        SELECT
            :run_id,
            o.order_id,
            'UNKNOWN_CUSTOMER',
            o.customer_id,
            o.product_id,
            o.order_timestamp,
            o.quantity,
            o.unit_price,
            o.status,
            :created_at
        FROM raw_orders AS o
        LEFT JOIN raw_customers AS c
            ON o.customer_id = c.customer_id
        WHERE c.customer_id IS NULL
        """,
        {"run_id": run_id, "created_at": created_at},
    )


def _insert_unknown_product_records(conn: sqlite3.Connection, run_id: str, created_at: str) -> None:
    conn.execute(
        """
        INSERT INTO quarantined_orders (
            run_id, order_id, reason, customer_id, product_id, order_timestamp,
            quantity, unit_price, status, created_at
        )
        SELECT
            :run_id,
            o.order_id,
            'UNKNOWN_PRODUCT',
            o.customer_id,
            o.product_id,
            o.order_timestamp,
            o.quantity,
            o.unit_price,
            o.status,
            :created_at
        FROM raw_orders AS o
        LEFT JOIN raw_products AS p
            ON o.product_id = p.product_id
        WHERE p.product_id IS NULL
        """,
        {"run_id": run_id, "created_at": created_at},
    )


def _insert_fact_orders(conn: sqlite3.Connection, run_id: str) -> None:
    conn.execute(
        """
        INSERT INTO fact_orders (
            run_id, order_id, customer_id, product_id, order_date,
            quantity, gross_amount, status
        )
        SELECT
            :run_id,
            o.order_id,
            o.customer_id,
            o.product_id,
            SUBSTR(o.order_timestamp, 1, 10) AS order_date,
            CAST(o.quantity AS INTEGER) AS quantity,
            ROUND(CAST(o.quantity AS REAL) * CAST(o.unit_price AS REAL), 2) AS gross_amount,
            LOWER(o.status) AS status
        FROM raw_orders AS o
        WHERE NOT EXISTS (
            SELECT 1
            FROM quarantined_orders AS q
            WHERE q.run_id = :run_id
              AND q.order_id = o.order_id
        )
        """,
        {"run_id": run_id},
    )


def _insert_daily_sales_mart(conn: sqlite3.Connection, run_id: str, sql_dir: Path) -> None:
    conn.execute(read_sql(sql_dir, "02_transform_daily_sales.sql"), {"run_id": run_id})


def _count(conn: sqlite3.Connection, table_name: str, run_id: str) -> int:
    return int(
        conn.execute(
            f"SELECT COUNT(*) FROM {table_name} WHERE run_id = ?",
            (run_id,),
        ).fetchone()[0]
    )
