from __future__ import annotations

import csv
import sqlite3
from pathlib import Path


SOURCE_TABLES = {
    "customers.csv": (
        "raw_customers",
        ["customer_id", "full_name", "country", "signup_date"],
    ),
    "products.csv": (
        "raw_products",
        ["product_id", "product_name", "category", "unit_price"],
    ),
    "orders.csv": (
        "raw_orders",
        ["order_id", "customer_id", "product_id", "order_timestamp", "quantity", "unit_price", "status"],
    ),
}


def load_all_sources(conn: sqlite3.Connection, raw_dir: Path) -> dict[str, int]:
    row_counts: dict[str, int] = {}

    for _, (table_name, _) in SOURCE_TABLES.items():
        conn.execute(f"DELETE FROM {table_name}")

    for filename, (table_name, columns) in SOURCE_TABLES.items():
        path = raw_dir / filename
        row_counts[table_name] = load_csv(conn, path, table_name, columns)

    conn.commit()
    return row_counts


def load_csv(conn: sqlite3.Connection, path: Path, table_name: str, columns: list[str]) -> int:
    if not path.exists():
        raise FileNotFoundError(f"Missing source file: {path}")

    with path.open("r", encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file)
        if reader.fieldnames != columns:
            raise ValueError(
                f"{path.name} has unexpected columns. Expected {columns}, got {reader.fieldnames}."
            )

        placeholders = ", ".join(["?"] * len(columns))
        column_list = ", ".join(columns)
        values = [tuple(row[column] for column in columns) for row in reader]

    if values:
        conn.executemany(
            f"INSERT INTO {table_name} ({column_list}) VALUES ({placeholders})",
            values,
        )

    return len(values)
