from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional, Tuple
import socket
import time

from app.engine.sql_sanitizer import sanitize_statement, split_statements


class DatabaseAdapter(ABC):
    """Abstract base adapter using Template Method for statement execution."""

    ENGINE_NAME: str = ""
    IDEMPOTENT_ERROR_TOKENS: Tuple[str, ...] = ()

    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.engine = (config.get("engine") or self.ENGINE_NAME).lower()
        raw_host = config.get("host", "localhost")
        # Auto-resolve localhost/127.0.0.1 to host.docker.internal inside docker
        if raw_host in ("localhost", "127.0.0.1"):
            try:
                socket.gethostbyname("host.docker.internal")
                raw_host = "host.docker.internal"
            except Exception:
                pass
        self.host = raw_host
        self.port = int(config.get("port", 3306))
        self.database = config.get("database", "")
        self.username = config.get("username", "")
        self.password = config.get("password", "")

        user_schema = config.get("schema") or config.get("schema_name")
        if user_schema:
            self.schema = str(user_schema).strip()
        elif self.engine in ("postgres", "postgresql"):
            self.schema = "public"
        elif self.engine == "oracle":
            self.schema = (self.username or "").upper()
        elif self.engine in ("sqlserver", "mssql"):
            self.schema = "dbo"
        else:
            self.schema = self.database

        self.version = config.get("version", "")

    @abstractmethod
    def test_connection(self) -> Dict[str, Any]:
        """Test connection and return latency, version, and status."""

    @abstractmethod
    def get_tables(self) -> List[str]:
        """Get list of table names."""

    @abstractmethod
    def get_schema_metadata(self, tables: Optional[List[str]] = None) -> Dict[str, Any]:
        """Extract columns, data types, keys, indexes, and constraints."""

    @abstractmethod
    def get_row_count(self, table_name: str) -> int:
        """Get row count for a table."""

    @abstractmethod
    def sample_table_data(self, table_name: str, limit: int = 100) -> List[Dict[str, Any]]:
        """Fetch sampled rows from table."""

    def _get_connection(self) -> Any:
        """Open a raw DB-API connection (overridden by live database adapters)."""
        raise NotImplementedError(f"{self.__class__.__name__} must implement _get_connection()")

    def _execute_cursor(self, cur: Any, clean_sql: str) -> int:
        """Execute a single sanitized SQL statement on a cursor and return rows affected."""
        cur.execute(clean_sql)
        return cur.rowcount if getattr(cur, "rowcount", None) and cur.rowcount > 0 else 0

    def _is_idempotent_error(self, err: Exception) -> bool:
        """Check whether an error indicates the DDL object already exists."""
        err_str = str(err)
        return any(token in err_str for token in self.IDEMPOTENT_ERROR_TOKENS)

    def execute_statement(self, sql: str, dry_run: bool = True) -> Dict[str, Any]:
        """
        Template method to execute single or multi-statement DDL/DML scripts
        with dialect sanitization, idempotence checks, and transactional rollback.
        """
        if dry_run:
            return {"success": True, "dry_run": True, "rows_affected": 0, "duration_ms": 0.0, "sql": sql}

        start = time.perf_counter()
        conn = self._get_connection()
        stmts = split_statements(sql) or ([sql.strip()] if sql.strip() else [])
        total_rows = 0
        target_engine = self.engine or self.ENGINE_NAME

        try:
            with conn.cursor() as cur:
                for stmt in stmts:
                    clean_sql = sanitize_statement(stmt, target_engine)
                    if not clean_sql:
                        continue
                    try:
                        total_rows += self._execute_cursor(cur, clean_sql)
                    except Exception as err:
                        if self._is_idempotent_error(err):
                            continue
                        raise err
            conn.commit()
            duration = round((time.perf_counter() - start) * 1000, 2)
            return {
                "success": True,
                "dry_run": False,
                "rows_affected": total_rows,
                "duration_ms": duration,
                "sql": sql,
            }
        except Exception as e:
            conn.rollback()
            duration = round((time.perf_counter() - start) * 1000, 2)
            return {
                "success": False,
                "dry_run": False,
                "error": str(e),
                "duration_ms": duration,
                "sql": sql,
            }
        finally:
            conn.close()
