import time
import logging
from typing import Dict, Any, List, Optional
import pymysql
from app.adapters.base import DatabaseAdapter

logger = logging.getLogger("dblens.mysql")


class MySQLAdapter(DatabaseAdapter):
    ENGINE_NAME = "mysql"
    IDEMPOTENT_ERROR_TOKENS = (
        "Duplicate key name",
        "already exists",
        "Duplicate column name",
        "Duplicate foreign key",
        "1061",
        "1050",
        "1060",
        "1826",
    )

    def _get_connection(self, timeout: int = 4):
        return pymysql.connect(
            host=self.host,
            port=self.port,
            user=self.username,
            password=self.password,
            database=self.database or None,
            connect_timeout=timeout,
            cursorclass=pymysql.cursors.DictCursor,
            charset="utf8mb4"
        )

    def test_connection(self) -> Dict[str, Any]:
        start = time.perf_counter()
        try:
            conn = self._get_connection()
            with conn.cursor() as cur:
                cur.execute("SELECT VERSION() AS ver, NOW() AS now")
                row = cur.fetchone()
                version = row.get("ver", "MySQL")
                now_str = str(row.get("now", ""))

                tables_count = 0
                if self.database:
                    cur.execute(
                        "SELECT COUNT(*) AS cnt FROM information_schema.tables WHERE table_schema = %s",
                        (self.database,)
                    )
                    t_row = cur.fetchone()
                    tables_count = t_row.get("cnt", 0) if t_row else 0

            conn.close()
            latency = round((time.perf_counter() - start) * 1000, 2)
            return {
                "success": True,
                "latency_ms": latency,
                "version": f"MySQL {version}",
                "server_time": now_str,
                "tables_count": tables_count,
                "message": f"Connected to MySQL {version} ({latency} ms)"
            }
        except Exception as e:
            latency = round((time.perf_counter() - start) * 1000, 2)
            return {
                "success": False,
                "latency_ms": latency,
                "error": str(e),
                "message": f"Failed to connect to MySQL at {self.host}:{self.port} - {e}"
            }

    def get_tables(self) -> List[str]:
        conn = self._get_connection()
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT table_name
                    FROM information_schema.tables
                    WHERE table_schema = %s AND table_type = 'BASE TABLE'
                    ORDER BY table_name
                """, (self.database,))
                rows = cur.fetchall()
                return [r["TABLE_NAME"] or r.get("table_name") for r in rows]
        finally:
            conn.close()

    def get_schema_metadata(self, tables: Optional[List[str]] = None) -> Dict[str, Any]:
        conn = self._get_connection()
        try:
            with conn.cursor() as cur:
                # Tables
                all_tables = self.get_tables()
                target_tables = [t for t in all_tables if tables is None or t in tables]

                result_tables: Dict[str, Any] = {}
                for tbl in target_tables:
                    result_tables[tbl] = {
                        "name": tbl,
                        "columns": {},
                        "primary_key": [],
                        "indexes": {},
                        "foreign_keys": {},
                        "row_count": self.get_row_count(tbl)
                    }

                if not target_tables:
                    return {"engine": "mysql", "version": self.version, "database": self.database, "tables": {}}

                # Columns
                cur.execute("""
                    SELECT
                        table_name, column_name, data_type, column_type, is_nullable,
                        column_default, column_key, character_maximum_length, numeric_precision
                    FROM information_schema.columns
                    WHERE table_schema = %s
                    ORDER BY table_name, ordinal_position
                """, (self.database,))
                for col in cur.fetchall():
                    tbl_name = col.get("TABLE_NAME") or col.get("table_name")
                    if tbl_name not in result_tables:
                        continue
                    col_name = col.get("COLUMN_NAME") or col.get("column_name")
                    is_pk = (col.get("COLUMN_KEY") or col.get("column_key") or "").upper() == "PRI"
                    result_tables[tbl_name]["columns"][col_name] = {
                        "name": col_name,
                        "data_type": (col.get("DATA_TYPE") or col.get("data_type") or "").upper(),
                        "raw_type": col.get("COLUMN_TYPE") or col.get("column_type"),
                        "nullable": (col.get("IS_NULLABLE") or col.get("is_nullable") or "").upper() == "YES",
                        "default_value": col.get("COLUMN_DEFAULT") or col.get("column_default"),
                        "char_length": col.get("CHARACTER_MAXIMUM_LENGTH") or col.get("character_maximum_length"),
                        "is_pk": is_pk
                    }
                    if is_pk and col_name not in result_tables[tbl_name]["primary_key"]:
                        result_tables[tbl_name]["primary_key"].append(col_name)

                # Indexes
                cur.execute("""
                    SELECT table_name, index_name, non_unique, column_name
                    FROM information_schema.statistics
                    WHERE table_schema = %s
                    ORDER BY table_name, index_name, seq_in_index
                """, (self.database,))
                for idx in cur.fetchall():
                    tbl_name = idx.get("TABLE_NAME") or idx.get("table_name")
                    if tbl_name not in result_tables:
                        continue
                    idx_name = idx.get("INDEX_NAME") or idx.get("index_name")
                    if idx_name.upper() == "PRIMARY":
                        continue
                    col_name = idx.get("COLUMN_NAME") or idx.get("column_name")
                    non_unique = idx.get("NON_UNIQUE") or idx.get("non_unique")
                    if idx_name not in result_tables[tbl_name]["indexes"]:
                        result_tables[tbl_name]["indexes"][idx_name] = {
                            "name": idx_name,
                            "columns": [col_name],
                            "unique": (non_unique == 0)
                        }
                    else:
                        result_tables[tbl_name]["indexes"][idx_name]["columns"].append(col_name)

                # Foreign Keys
                cur.execute("""
                    SELECT
                        kcu.table_name, kcu.constraint_name, kcu.column_name,
                        kcu.referenced_table_name, kcu.referenced_column_name
                    FROM information_schema.key_column_usage kcu
                    WHERE kcu.table_schema = %s AND kcu.referenced_table_name IS NOT NULL
                """, (self.database,))
                for fk in cur.fetchall():
                    tbl_name = fk.get("TABLE_NAME") or fk.get("table_name")
                    if tbl_name not in result_tables:
                        continue
                    cname = fk.get("CONSTRAINT_NAME") or fk.get("constraint_name")
                    result_tables[tbl_name]["foreign_keys"][cname] = {
                        "name": cname,
                        "column": fk.get("COLUMN_NAME") or fk.get("column_name"),
                        "ref_table": fk.get("REFERENCED_TABLE_NAME") or fk.get("referenced_table_name"),
                        "ref_column": fk.get("REFERENCED_COLUMN_NAME") or fk.get("referenced_column_name")
                    }

                return {
                    "engine": "mysql",
                    "version": self.version,
                    "database": self.database,
                    "tables": result_tables
                }
        finally:
            conn.close()

    def get_row_count(self, table_name: str) -> int:
        try:
            conn = self._get_connection()
            with conn.cursor() as cur:
                cur.execute(f"SELECT COUNT(*) AS cnt FROM `{self.database}`.`{table_name}`")
                row = cur.fetchone()
                return int(row["cnt"]) if row else 0
        except Exception:
            return 0

    def sample_table_data(self, table_name: str, limit: int = 100) -> List[Dict[str, Any]]:
        conn = self._get_connection()
        try:
            with conn.cursor() as cur:
                cur.execute(f"SELECT * FROM `{self.database}`.`{table_name}` LIMIT %s", (limit,))
                rows = cur.fetchall()
                # Clean up datetime / non-serializable objects
                cleaned = []
                for r in rows:
                    c = {}
                    for k, v in r.items():
                        c[k] = str(v) if v is not None and not isinstance(v, (int, float, bool, str)) else v
                    cleaned.append(c)
                return cleaned
        finally:
            conn.close()

    def _execute_cursor(self, cur: Any, clean_sql: str) -> int:
        affected = cur.execute(clean_sql)
        return affected if affected and affected > 0 else 0

