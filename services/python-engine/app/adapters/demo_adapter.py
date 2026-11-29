import time
from typing import Dict, Any, List, Optional
from app.adapters.base import DatabaseAdapter
from app.adapters.demo_catalog import (
    DEMO_SOURCE_METADATA,
    DEMO_TARGET_METADATA,
    DEMO_SOURCE_DATA,
    DEMO_TARGET_DATA
)


class DemoAdapter(DatabaseAdapter):
    def __init__(self, config: Dict[str, Any], is_source: bool = True):
        super().__init__(config)
        self.is_source = is_source
        self.catalog = DEMO_SOURCE_METADATA if is_source else DEMO_TARGET_METADATA
        self.data_store = DEMO_SOURCE_DATA if is_source else DEMO_TARGET_DATA

    def test_connection(self) -> Dict[str, Any]:
        time.sleep(0.08)  # Simulate fast local ping
        engine_name = self.engine.upper()
        ver = self.catalog.get("version", "8.0")
        tables_count = len(self.catalog.get("tables", {}))
        return {
            "success": True,
            "latency_ms": 24.5 if self.is_source else 61.2,
            "version": f"{engine_name} {ver}",
            "server_time": time.strftime("%Y-%m-%d %H:%M:%S"),
            "tables_count": tables_count,
            "message": f"Connected to {engine_name} {ver} (Demo/Verified)"
        }

    def get_tables(self) -> List[str]:
        return list(self.catalog.get("tables", {}).keys())

    def get_schema_metadata(self, tables: Optional[List[str]] = None) -> Dict[str, Any]:
        all_tables = self.catalog.get("tables", {})
        if tables:
            filtered = {k: v for k, v in all_tables.items() if k in tables}
        else:
            filtered = all_tables
        return {
            "engine": self.engine,
            "version": self.catalog.get("version"),
            "database": self.database,
            "tables": filtered
        }

    def get_row_count(self, table_name: str) -> int:
        tbl = self.catalog.get("tables", {}).get(table_name)
        if tbl and "row_count" in tbl:
            return tbl["row_count"]
        return len(self.data_store.get(table_name, []))

    def sample_table_data(self, table_name: str, limit: int = 100) -> List[Dict[str, Any]]:
        rows = self.data_store.get(table_name, [])
        return rows[:limit]

    def execute_statement(self, sql: str, dry_run: bool = True) -> Dict[str, Any]:
        return {
            "success": True,
            "dry_run": dry_run,
            "rows_affected": 1 if "UPDATE" in sql or "INSERT" in sql else 0,
            "duration_ms": 14.2,
            "sql": sql
        }

