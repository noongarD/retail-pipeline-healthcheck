from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from pipeline.config import PipelineConfig
from pipeline.db import initialise_database, managed_connection
from pipeline.ingest import load_all_sources
from pipeline.monitor import export_reports, finish_run, start_run
from pipeline.quality import count_failed_checks, run_quality_checks
from pipeline.transform import run_transformations


@dataclass(frozen=True)
class PipelineResult:
    run_id: str
    status: str
    rows_ingested: int
    rows_valid: int
    rows_quarantined: int
    failed_checks: int


def run_pipeline(config: PipelineConfig | None = None, fail_on_quality: bool = False) -> PipelineResult:
    config = config or PipelineConfig.default()
    config.ensure_directories()

    with managed_connection(config.warehouse_path) as conn:
        initialise_database(conn, config.sql_dir)
        run_id = start_run(conn, config.source_system)

        try:
            source_counts = load_all_sources(conn, config.raw_dir)
            rows_ingested = sum(source_counts.values())

            quality_results = run_quality_checks(conn, run_id)
            failed_checks = count_failed_checks(quality_results)

            transform_stats = run_transformations(conn, run_id, config.sql_dir)
            status = "SUCCESS"
            if failed_checks:
                status = "FAILED" if fail_on_quality else "SUCCESS_WITH_WARNINGS"

            finish_run(
                conn=conn,
                run_id=run_id,
                status=status,
                rows_ingested=rows_ingested,
                rows_valid=transform_stats.rows_valid,
                rows_quarantined=transform_stats.rows_quarantined,
                failed_checks=failed_checks,
            )
            export_reports(conn, config.reports_dir, run_id)
            return PipelineResult(
                run_id=run_id,
                status=status,
                rows_ingested=rows_ingested,
                rows_valid=transform_stats.rows_valid,
                rows_quarantined=transform_stats.rows_quarantined,
                failed_checks=failed_checks,
            )
        except Exception as exc:
            _mark_failed(conn, run_id, exc)
            raise


def _mark_failed(conn: sqlite3.Connection, run_id: str, exc: Exception) -> None:
    finish_run(
        conn=conn,
        run_id=run_id,
        status="FAILED",
        rows_ingested=0,
        rows_valid=0,
        rows_quarantined=0,
        failed_checks=0,
        error_message=str(exc),
    )
