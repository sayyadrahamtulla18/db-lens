import time
import logging
from typing import Dict, Any, List, Optional
import oracledb
from app.adapters.base import DatabaseAdapter

logger = logging.getLogger("dblens.oracle")
oracledb.defaults.fetch_lobs = False


class OracleAdapter(DatabaseAdapter):
    ENGINE_NAME = "oracle"
    IDEMPOTENT_ERROR_TOKENS = ("ORA-00955", "ORA-01430", "ORA-02275", "ORA-02260")

    def _get_connection(self, timeout: int = 4):
        # Thin mode connection
        dsn = f"{self.host}:{self.port}/{self.database}"
        return oracledb.connect(
            user=self.username,
            password=self.password,
            dsn=dsn,
            tcp_connect_timeout=timeout
        )

    def test_connection(self) -> Dict[str, Any]:
        start = time.perf_counter()
        try:
            conn = self._get_connection()
            with conn.cursor() as cur:
                cur.execute("SELECT banner FROM v$version WHERE ROWNUM = 1")
                row = cur.fetchone()
                version = row[0] if row else "Oracle Database"
                cur.execute("SELECT TO_CHAR(SYSDATE, 'YYYY-MM-DD HH24:MI:SS') FROM dual")
                now_str = cur.fetchone()[0]

                schema_name = (self.schema or self.username or "NETRAA").upper()
                cur.execute("SELECT COUNT(*) FROM all_tables WHERE owner = :1", [schema_name])
                t_row = cur.fetchone()
                tables_count = t_row[0] if t_row else 0

            conn.close()
            latency = round((time.perf_counter() - start) * 1000, 2)
            short_ver = version.split(" - ")[0] if " - " in version else version
            return {
                "success": True,
                "latency_ms": latency,
                "version": short_ver,
                "server_time": now_str,
                "tables_count": tables_count,
                "message": f"Connected to Oracle ({latency} ms)"
            }
        except Exception as e:
            latency = round((time.perf_counter() - start) * 1000, 2)
            return {
                "success": False,
                "latency_ms": latency,
                "error": str(e),
                "message": f"Failed to connect to Oracle at {self.host}:{self.port}/{self.database} - {e}"
            }

    def _effective_schema(self) -> str:
        if self.schema and self.schema.upper() not in ("XEPDB1", "FREEPDB1", "FREE", "ORCL", (self.database or "").upper()):
            return self.schema.upper()
        return (self.username or "NETRAA").upper()

    def get_tables(self) -> List[str]:
        schema_name = self._effective_schema()
        conn = self._get_connection()
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT table_name
                    FROM all_tables
                    WHERE owner = :1
                    ORDER BY table_name
                """, [schema_name])
                rows = cur.fetchall()
                return [r[0] for r in rows]
        finally:
            conn.close()

    def get_schema_metadata(self, tables: Optional[List[str]] = None) -> Dict[str, Any]:
        schema_name = self._effective_schema()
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
                    return {"engine": "oracle", "version": self.version, "database": self.database, "tables": {}}

                # Columns
                cur.execute("""
                    SELECT table_name, column_name, data_type, data_length, data_precision, data_scale, nullable, data_default
                    FROM all_tab_columns
                    WHERE owner = :1
                    ORDER BY table_name, column_id
                """, [schema_name])
                for col in cur.fetchall():
                    tbl_name = col[0]
                    if tbl_name not in result_tables:
                        continue
                    col_name = col[1]
                    dtype = col[2]
                    dlength = col[3]
                    dprec = col[4]
                    dscale = col[5]
                    raw_type = f"{dtype}({dprec},{dscale})" if dprec and dscale else f"{dtype}({dlength})" if dlength else dtype
                    result_tables[tbl_name]["columns"][col_name] = {
                        "name": col_name,
                        "data_type": dtype.upper(),
                        "raw_type": raw_type,
                        "nullable": col[6] == "Y",
                        "default_value": col[7].strip() if col[7] else None,
                        "char_length": dlength,
                        "is_pk": False
                    }

                # Indexes
                cur.execute("""
                    SELECT aic.table_name, aic.index_name, aic.column_name, ai.uniqueness
                    FROM all_ind_columns aic
                    JOIN all_indexes ai ON aic.index_owner = ai.owner AND aic.index_name = ai.index_name
                    WHERE aic.table_owner = :1
                      AND NOT aic.index_name LIKE 'SYS_IL%'
                      AND aic.index_name NOT IN (SELECT constraint_name FROM all_constraints WHERE owner = :2 AND constraint_type = 'P')
                    ORDER BY aic.table_name, aic.index_name, aic.column_position
                """, [schema_name, schema_name])
                for idx in cur.fetchall():
                    tbl_name = idx[0]
                    if tbl_name not in result_tables:
                        continue
                    idx_name = idx[1]
                    col_name = idx[2]
                    is_unique = (idx[3] == "UNIQUE")
                    if idx_name not in result_tables[tbl_name]["indexes"]:
                        result_tables[tbl_name]["indexes"][idx_name] = {
                            "name": idx_name,
                            "columns": [col_name],
                            "unique": is_unique
                        }
                    else:
                        result_tables[tbl_name]["indexes"][idx_name]["columns"].append(col_name)

                # PKs & FKs
                cur.execute("""
                    SELECT ac.table_name, ac.constraint_name, ac.constraint_type, acc.column_name,
                           r_ac.table_name AS ref_table, r_acc.column_name AS ref_column
                    FROM all_constraints ac
                    JOIN all_cons_columns acc
                      ON ac.owner = acc.owner AND ac.constraint_name = acc.constraint_name
                    LEFT JOIN all_constraints r_ac
                      ON ac.r_owner = r_ac.owner AND ac.r_constraint_name = r_ac.constraint_name
                    LEFT JOIN all_cons_columns r_acc
                      ON r_ac.owner = r_acc.owner AND r_ac.constraint_name = r_acc.constraint_name AND acc.position = r_acc.position
                    WHERE ac.owner = :1 AND ac.constraint_type IN ('P', 'R')
                """, [schema_name])
                for row in cur.fetchall():
                    tbl_name = row[0]
                    cname = row[1]
                    ctype = row[2]
                    col_name = row[3]
                    ref_table = row[4]
                    ref_col = row[5] or "ID"
                    if tbl_name in result_tables:
                        if ctype == "P":
                            result_tables[tbl_name]["primary_key"].append(col_name)
                            if col_name in result_tables[tbl_name]["columns"]:
                                result_tables[tbl_name]["columns"][col_name]["is_pk"] = True
                        elif ctype == "R":
                            result_tables[tbl_name]["foreign_keys"][cname] = {
                                "name": cname,
                                "column": col_name,
                                "ref_table": ref_table,
                                "ref_column": ref_col
                            }

                return {
                    "engine": "oracle",
                    "version": self.version,
                    "database": self.database,
                    "tables": result_tables
                }
        finally:
            conn.close()

    def get_row_count(self, table_name: str) -> int:
        schema_name = (self.schema or self.username or "NETRAA").upper()
        try:
            conn = self._get_connection()
            with conn.cursor() as cur:
                cur.execute(f'SELECT COUNT(*) FROM "{schema_name}"."{table_name}"')
                row = cur.fetchone()
                return int(row[0]) if row else 0
        except Exception:
            return 0

    def sample_table_data(self, table_name: str, limit: int = 100) -> List[Dict[str, Any]]:
        schema_name = (self.schema or self.username or "NETRAA").upper()
        conn = self._get_connection()
        try:
            with conn.cursor() as cur:
                cur.execute(f'SELECT * FROM "{schema_name}"."{table_name}" FETCH FIRST :1 ROWS ONLY', [limit])
                cols = [d[0] for d in cur.description]
                rows = cur.fetchall()
                cleaned = []
                for r in rows:
                    c = {}
                    for col_name, val in zip(cols, r):
                        c[col_name] = str(val) if val is not None and not isinstance(val, (int, float, bool, str)) else val
                    cleaned.append(c)
                return cleaned
        finally:
            conn.close()



