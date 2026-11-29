import time
import logging
from typing import Dict, Any, List, Optional
import pymssql
from app.adapters.base import DatabaseAdapter

logger = logging.getLogger("dblens.mssql")


class MSSQLAdapter(DatabaseAdapter):
    ENGINE_NAME = "sqlserver"
    IDEMPOTENT_ERROR_TOKENS = (
        "already an object",
        "already exists",
        "already has a primary key",
        "2714",
        "1913",
        "1779",
    )

    def _get_connection(self, timeout: int = 4):
        return pymssql.connect(
            server=self.host,
            port=self.port,
            user=self.username,
            password=self.password,
            database=self.database or None,
            timeout=timeout,
            as_dict=True
        )

    def test_connection(self) -> Dict[str, Any]:
        start = time.perf_counter()
        try:
            conn = self._get_connection()
            with conn.cursor() as cur:
                cur.execute("SELECT @@VERSION AS ver, GETDATE() AS now")
                row = cur.fetchone()
                version = row.get("ver", "SQL Server")
                now_str = str(row.get("now", ""))

                tables_count = 0
                if self.database:
                    cur.execute("SELECT COUNT(*) AS cnt FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_TYPE = 'BASE TABLE'")
                    t_row = cur.fetchone()
                    tables_count = t_row.get("cnt", 0) if t_row else 0

            conn.close()
            latency = round((time.perf_counter() - start) * 1000, 2)
            short_ver = version.split("\n")[0] if "\n" in version else version
            return {
                "success": True,
                "latency_ms": latency,
                "version": short_ver,
                "server_time": now_str,
                "tables_count": tables_count,
                "message": f"Connected to MSSQL ({latency} ms)"
            }
        except Exception as e:
            latency = round((time.perf_counter() - start) * 1000, 2)
            return {
                "success": False,
                "latency_ms": latency,
                "error": str(e),
                "message": f"Failed to connect to SQL Server at {self.host}:{self.port} - {e}"
            }

    def get_tables(self) -> List[str]:
        conn = self._get_connection()
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT TABLE_NAME
                    FROM INFORMATION_SCHEMA.TABLES
                    WHERE TABLE_TYPE = 'BASE TABLE'
                    ORDER BY TABLE_NAME
                """)
                rows = cur.fetchall()
                return [r.get("TABLE_NAME") for r in rows]
        finally:
            conn.close()

    def get_schema_metadata(self, tables: Optional[List[str]] = None) -> Dict[str, Any]:
        conn = self._get_connection()
        try:
            with conn.cursor() as cur:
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
                    return {"engine": "sqlserver", "version": self.version, "database": self.database, "tables": {}}

                # Columns
                cur.execute("""
                    SELECT TABLE_NAME, COLUMN_NAME, DATA_TYPE, IS_NULLABLE,
                           COLUMN_DEFAULT, CHARACTER_MAXIMUM_LENGTH, NUMERIC_PRECISION
                    FROM INFORMATION_SCHEMA.COLUMNS
                    ORDER BY TABLE_NAME, ORDINAL_POSITION
                """)
                for col in cur.fetchall():
                    tbl_name = col.get("TABLE_NAME")
                    if tbl_name not in result_tables:
                        continue
                    col_name = col.get("COLUMN_NAME")
                    result_tables[tbl_name]["columns"][col_name] = {
                        "name": col_name,
                        "data_type": (col.get("DATA_TYPE") or "").upper(),
                        "raw_type": col.get("DATA_TYPE"),
                        "nullable": (col.get("IS_NULLABLE") or "").upper() == "YES",
                        "default_value": col.get("COLUMN_DEFAULT"),
                        "char_length": col.get("CHARACTER_MAXIMUM_LENGTH"),
                        "is_pk": False
                    }

                # Primary Keys
                cur.execute("""
                    SELECT ku.TABLE_NAME, ku.COLUMN_NAME
                    FROM INFORMATION_SCHEMA.TABLE_CONSTRAINTS tc
                    JOIN INFORMATION_SCHEMA.KEY_COLUMN_USAGE ku
                      ON tc.CONSTRAINT_NAME = ku.CONSTRAINT_NAME
                    WHERE tc.CONSTRAINT_TYPE = 'PRIMARY KEY'
                """)
                for pk in cur.fetchall():
                    tbl_name = pk.get("TABLE_NAME")
                    col_name = pk.get("COLUMN_NAME")
                    if tbl_name in result_tables:
                        result_tables[tbl_name]["primary_key"].append(col_name)
                        if col_name in result_tables[tbl_name]["columns"]:
                            result_tables[tbl_name]["columns"][col_name]["is_pk"] = True

                # Indexes
                schema_name = self.schema or "dbo"
                cur.execute("""
                    SELECT
                        t.name AS table_name,
                        i.name AS index_name,
                        c.name AS column_name,
                        i.is_unique
                    FROM sys.indexes i
                    JOIN sys.tables t ON i.object_id = t.object_id
                    JOIN sys.index_columns ic ON i.object_id = ic.object_id AND i.index_id = ic.index_id
                    JOIN sys.columns c ON ic.object_id = c.object_id AND ic.column_id = c.column_id
                    JOIN sys.schemas s ON t.schema_id = s.schema_id
                    WHERE s.name = %s AND i.is_primary_key = 0 AND i.name IS NOT NULL
                    ORDER BY t.name, i.name, ic.key_ordinal
                """, (schema_name,))
                for idx in cur.fetchall():
                    tbl_name = idx.get("table_name")
                    if tbl_name not in result_tables:
                        continue
                    idx_name = idx.get("index_name")
                    col_name = idx.get("column_name")
                    is_unique = bool(idx.get("is_unique"))
                    if idx_name not in result_tables[tbl_name]["indexes"]:
                        result_tables[tbl_name]["indexes"][idx_name] = {
                            "name": idx_name,
                            "columns": [col_name],
                            "unique": is_unique
                        }
                    else:
                        result_tables[tbl_name]["indexes"][idx_name]["columns"].append(col_name)

                # Foreign Keys
                cur.execute("""
                    SELECT
                        obj.name AS constraint_name,
                        tab1.name AS table_name,
                        col1.name AS column_name,
                        tab2.name AS ref_table,
                        col2.name AS ref_column
                    FROM sys.foreign_key_columns fkc
                    JOIN sys.objects obj ON obj.object_id = fkc.constraint_object_id
                    JOIN sys.tables tab1 ON tab1.object_id = fkc.parent_object_id
                    JOIN sys.schemas sch ON tab1.schema_id = sch.schema_id
                    JOIN sys.columns col1 ON col1.column_id = parent_column_id AND col1.object_id = tab1.object_id
                    JOIN sys.tables tab2 ON tab2.object_id = fkc.referenced_object_id
                    JOIN sys.columns col2 ON col2.column_id = referenced_column_id AND col2.object_id = tab2.object_id
                    WHERE sch.name = %s
                """, (schema_name,))
                for fk in cur.fetchall():
                    tbl_name = fk.get("table_name")
                    if tbl_name in result_tables:
                        cname = fk.get("constraint_name")
                        result_tables[tbl_name]["foreign_keys"][cname] = {
                            "name": cname,
                            "column": fk.get("column_name"),
                            "ref_table": fk.get("ref_table"),
                            "ref_column": fk.get("ref_column")
                        }

                return {
                    "engine": "sqlserver",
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
                cur.execute(f"SELECT COUNT(*) AS cnt FROM [{table_name}]")
                row = cur.fetchone()
                return int(row["cnt"]) if row else 0
        except Exception:
            return 0

    def sample_table_data(self, table_name: str, limit: int = 100) -> List[Dict[str, Any]]:
        conn = self._get_connection()
        try:
            with conn.cursor() as cur:
                cur.execute(f"SELECT TOP {limit} * FROM [{table_name}]")
                rows = cur.fetchall()
                cleaned = []
                for r in rows:
                    c = {}
                    for k, v in dict(r).items():
                        c[k] = str(v) if v is not None and not isinstance(v, (int, float, bool, str)) else v
                    cleaned.append(c)
                return cleaned
        finally:
            conn.close()



