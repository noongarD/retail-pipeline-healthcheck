from __future__ import annotations

import shutil
import sys
import tempfile
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from pipeline import PipelineConfig, run_pipeline
from pipeline.db import managed_connection


class RetailPipelineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        self.raw_dir = self.root / "raw"
        shutil.copytree(PROJECT_ROOT / "data" / "raw", self.raw_dir)
        self.config = PipelineConfig(
            raw_dir=self.raw_dir,
            warehouse_path=self.root / "warehouse" / "retail_warehouse.db",
            reports_dir=self.root / "reports",
            sql_dir=PROJECT_ROOT / "sql",
        )

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_pipeline_quarantines_bad_records_and_builds_mart(self) -> None:
        result = run_pipeline(self.config)

        self.assertEqual(result.status, "SUCCESS_WITH_WARNINGS")
        self.assertEqual(result.rows_ingested, 21)
        self.assertEqual(result.rows_valid, 6)
        self.assertEqual(result.rows_quarantined, 5)
        self.assertEqual(result.failed_checks, 3)
        self.assertTrue((self.config.reports_dir / "latest_summary.md").exists())
        self.assertTrue((self.config.reports_dir / "daily_sales.csv").exists())

    def test_latest_run_contains_quality_and_mart_rows(self) -> None:
        result = run_pipeline(self.config)

        with managed_connection(self.config.warehouse_path) as conn:
            failed_check_names = {
                row["check_name"]
                for row in conn.execute(
                    """
                    SELECT check_name
                    FROM quality_results
                    WHERE run_id = ?
                      AND passed = 0
                    """,
                    (result.run_id,),
                )
            }
            reasons = {
                row["reason"]
                for row in conn.execute(
                    """
                    SELECT DISTINCT reason
                    FROM quarantined_orders
                    WHERE run_id = ?
                    """,
                    (result.run_id,),
                )
            }
            mart_count = conn.execute(
                "SELECT COUNT(*) FROM mart_daily_sales WHERE run_id = ?",
                (result.run_id,),
            ).fetchone()[0]

        self.assertEqual(
            failed_check_names,
            {
                "duplicate_order_ids",
                "invalid_customer_or_product_reference",
                "invalid_order_quantity",
            },
        )
        self.assertEqual(
            reasons,
            {
                "DUPLICATE_ORDER_ID",
                "INVALID_QUANTITY",
                "UNKNOWN_CUSTOMER",
                "UNKNOWN_PRODUCT",
            },
        )
        self.assertGreater(mart_count, 0)


if __name__ == "__main__":
    unittest.main()
