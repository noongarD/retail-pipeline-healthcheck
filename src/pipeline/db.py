from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from collections.abc import Iterator
from pathlib import Path


def connect(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


@contextmanager
def managed_connection(db_path: Path) -> Iterator[sqlite3.Connection]:
    conn = connect(db_path)
    try:
        yield conn
    finally:
        conn.close()


def initialise_database(conn: sqlite3.Connection, sql_dir: Path) -> None:
    schema_path = sql_dir / "01_schema.sql"
    conn.executescript(schema_path.read_text(encoding="utf-8"))
    conn.commit()


def read_sql(sql_dir: Path, filename: str) -> str:
    return (sql_dir / filename).read_text(encoding="utf-8")
