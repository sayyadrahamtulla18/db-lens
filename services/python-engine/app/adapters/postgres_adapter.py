import time
import logging
from typing import Dict, Any, List, Optional
import psycopg2
import psycopg2.extras
from app.adapters.base import DatabaseAdapter

logger = logging.getLogger("dblens.postgres")


class PostgresAdapter(DatabaseAdapter):
    ENGINE_NAME = "postgresql"
    IDEMPOTENT_ERROR_TOKENS = ("already exists", "42710", "42P07", "42701")

    def _get_connection(self, timeout: int = 4):
        return psycopg2.connect(
            host=self.host,
            port=self.port,
            user=self.username,
            password=self.password,
            dbname=self.database,
            connect_timeout=timeout
        )

    def _effective_schema(self) -> str:
        if self.schema and self.schema != self.database:
            return self.schema
        return "public"

    def test_connection(self) -> Dict[str, Any]:
        start = time.perf_counter()
        try:
            conn = self._get_connection()
            with conn.cursor(cursor_factory=psycopg2.extras.DictCursor) as cur:
                cur.execute("SELECT version() AS ver, NOW() AS now")
                row = cur.fetchone()
                version = row["ver"]
                now_str = str(row["now"])

                schema_name = self._effective_schema()
                cur.execute(
                    "SELECT COUNT(*) AS cnt FROM information_schema.tables WHERE table_schema = %s AND table_type = 'BASE TABLE'",
                    (schema_name,)
                )
                t_row = cur.fetchone()
                tables_count = t_row["cnt"] if t_row else 0

            conn.close()
            latency = round((time.perf_counter() - start) * 1000, 2)
            short_ver = version.split(" on ")[0] if " on " in version else version
            return {
                "success": True,
                "latency_ms": latency,
                "version": short_ver,
                "server_time": now_str,
                "tables_count": tables_count,
                "message": f"Connected to {short_ver} ({latency} ms)"
            }
        except Exception as e:
            latency = round((time.perf_counter() - start) * 1000, 2)
            return {
                "success": False,
                "latency_ms": latency,
                "error": str(e),
                "message": f"Failed to connect to PostgreSQL at {self.host}:{self.port} - {e}"
            }

    def get_tables(self) -> List[str]:
        schema_name = self._effective_schema()
        conn = self._get_connection()
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT table_name
                    FROM information_schema.tables
                    WHERE table_schema = %s AND table_type = 'BASE TABLE'
                    ORDER BY table_name
                """, (schema_name,))
                rows = cur.fetchall()
                return [r[0] for r in rows]
        finally:
            conn.close()

    def get_schema_metadata(self, tables: Optional[List[str]] = None) -> Dict[str, Any]:
        schema_name = self._effective_schema()
        conn = self._get_connection()
        try:
            with conn.cursor(cursor_factory=psycopg2.extras.DictCursor) as cur:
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
                    return {"engine": "postgresql", "version": self.version, "database": self.database, "tables": {}}

                # Columns
                cur.execute("""
                    SELECT table_name, column_name, data_type, udt_name, is_nullable,
                           column_default, character_maximum_length, numeric_precision
                    FROM information_schema.columns
                    WHERE table_schema = %s
                    ORDER BY table_name, ordinal_position
                """, (schema_name,))
                for col in cur.fetchall():
                    tbl_name = col["table_name"]
                    if tbl_name not in result_tables:
                        continue
                    col_name = col["column_name"]
                    result_tables[tbl_name]["columns"][col_name] = {
                        "name": col_name,
                        "data_type": (col["data_type"] or col["udt_name"] or "").upper(),
                        "raw_type": col["udt_name"],
                        "nullable": col["is_nullable"].upper() == "YES",
                        "default_value": col["column_default"],
                        "char_length": col["character_maximum_length"],
                        "is_pk": False
                    }

                # Primary Keys
                cur.execute("""
                    SELECT tc.table_name, ccu.column_name
                    FROM information_schema.table_constraints tc
                    JOIN information_schema.constraint_column_usage ccu
                      ON tc.constraint_name = ccu.constraint_name AND tc.table_schema = ccu.table_schema
                    WHERE tc.constraint_type = 'PRIMARY KEY' AND tc.table_schema = %s
                """, (schema_name,))
                for pk in cur.fetchall():
                    tbl_name = pk["table_name"]
                    col_name = pk["column_name"]
                    if tbl_name in result_tables:
                        result_tables[tbl_name]["primary_key"].append(col_name)
                        if col_name in result_tables[tbl_name]["columns"]:
                            result_tables[tbl_name]["columns"][col_name]["is_pk"] = True

                # Indexes
                cur.execute("""
                    SELECT
                        t.relname AS table_name,
                        i.relname AS index_name,
                        a.attname AS column_name,
                        ix.indisunique AS is_unique
                    FROM pg_class t
                    JOIN pg_index ix ON t.oid = ix.indrelid
                    JOIN pg_class i ON i.oid = ix.indexrelid
                    JOIN pg_namespace n ON n.oid = t.relnamespace
                    JOIN pg_attribute a ON a.attrelid = t.oid AND a.attnum = ANY(ix.indkey)
                    WHERE n.nspname = %s
                      AND NOT ix.indisprimary
                    ORDER BY t.relname, i.relname, a.attnum
                """, (schema_name,))
                for idx in cur.fetchall():
                    tbl_name = idx["table_name"]
                    if tbl_name not in result_tables:
                        continue
                    idx_name = idx["index_name"]
                    col_name = idx["column_name"]
                    is_unique = bool(idx["is_unique"])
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
                    SELECT tc.constraint_name, tc.table_name, kcu.column_name,
                           ccu.table_name AS foreign_table_name,
                           ccu.column_name AS foreign_column_name
                    FROM information_schema.table_constraints AS tc
                    JOIN information_schema.key_column_usage AS kcu
                      ON tc.constraint_name = kcu.constraint_name AND tc.table_schema = kcu.table_schema
                    JOIN information_schema.constraint_column_usage AS ccu
                      ON ccu.constraint_name = tc.constraint_name AND ccu.table_schema = tc.table_schema
                    WHERE tc.constraint_type = 'FOREIGN KEY' AND tc.table_schema = %s
                """, (schema_name,))
                for fk in cur.fetchall():
                    tbl_name = fk["table_name"]
                    if tbl_name in result_tables:
                        cname = fk["constraint_name"]
                        result_tables[tbl_name]["foreign_keys"][cname] = {
                            "name": cname,
                            "column": fk["column_name"],
                            "ref_table": fk["foreign_table_name"],
                            "ref_column": fk["foreign_column_name"]
                        }

                return {
                    "engine": "postgresql",
                    "version": self.version,
                    "database": self.database,
                    "tables": result_tables
                }
        finally:
            conn.close()

    def get_row_count(self, table_name: str) -> int:
        schema_name = self.schema or "public"
        try:
            conn = self._get_connection()
            with conn.cursor() as cur:
                cur.execute(f'SELECT COUNT(*) FROM "{schema_name}"."{table_name}"')
                row = cur.fetchone()
                return int(row[0]) if row else 0
        except Exception:
            return 0

    def sample_table_data(self, table_name: str, limit: int = 100) -> List[Dict[str, Any]]:
        schema_name = self.schema or "public"
        conn = self._get_connection()
        try:
            with conn.cursor(cursor_factory=psycopg2.extras.DictCursor) as cur:
                cur.execute(f'SELECT * FROM "{schema_name}"."{table_name}" LIMIT %s', (limit,))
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



