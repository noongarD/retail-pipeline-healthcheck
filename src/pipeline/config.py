from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class PipelineConfig:
    raw_dir: Path
    warehouse_path: Path
    reports_dir: Path
    sql_dir: Path
    source_system: str = "local-retail-csv"

    @classmethod
    def default(cls) -> "PipelineConfig":
        return cls(
            raw_dir=PROJECT_ROOT / "data" / "raw",
            warehouse_path=PROJECT_ROOT / "data" / "warehouse" / "retail_warehouse.db",
            reports_dir=PROJECT_ROOT / "reports",
            sql_dir=PROJECT_ROOT / "sql",
        )

    def with_overrides(
        self,
        raw_dir: Path | None = None,
        warehouse_path: Path | None = None,
        reports_dir: Path | None = None,
    ) -> "PipelineConfig":
        return PipelineConfig(
            raw_dir=raw_dir or self.raw_dir,
            warehouse_path=warehouse_path or self.warehouse_path,
            reports_dir=reports_dir or self.reports_dir,
            sql_dir=self.sql_dir,
            source_system=self.source_system,
        )

    def ensure_directories(self) -> None:
        self.raw_dir.mkdir(parents=True, exist_ok=True)
        self.warehouse_path.parent.mkdir(parents=True, exist_ok=True)
        self.reports_dir.mkdir(parents=True, exist_ok=True)
