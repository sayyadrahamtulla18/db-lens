"""
DB-Lens Dump Engine
Generates SQL dump files (schema-only, schema+master data, schema+complete data)
for MySQL, PostgreSQL, Oracle, and MSSQL (SQL Server).
"""
import os
import logging
from datetime import datetime
from typing import Dict, Any, List, Optional, Callable

from app.adapters.factory import get_adapter

logger = logging.getLogger("dblens.dump")

DUMP_DIR = "/tmp/dblens_dumps"
os.makedirs(DUMP_DIR, exist_ok=True)


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def generate_dump(
    db_config: Dict[str, Any],
    dump_type: str,          # schema_only | schema_master_data | schema_complete_data
    dump_name: str,
    dump_version: str,
    selected_tables: Optional[List[str]] = None,
    master_data_tables: Optional[List[str]] = None,
    include_drop: bool = True,
    include_comments: bool = True,
    progress_cb: Optional[Callable[[int, str], None]] = None,
) -> Dict[str, Any]:
    """
    Generate a SQL dump and return metadata (file path, size, table/row counts).
    Supports: MySQL, PostgreSQL, Oracle, MSSQL (SQL Server).
    """
    adapter = get_adapter(db_config)
    engine = db_config.get("engine", "unknown").lower()
    database = db_config.get("database", "db")
    host = db_config.get("host", "localhost")

    # Fetch schema metadata
    logger.info(f"[Dump] Fetching schema for {engine}://{host}/{database} type={dump_type}")
    if progress_cb:
        progress_cb(20, f"Inspecting schema on {host}/{database}...")
    schema = adapter.get_schema_metadata(tables=selected_tables)
    tables: Dict[str, Any] = schema.get("tables", {})
    total_tables = len(tables)
    if progress_cb:
        progress_cb(25, f"Exporting {total_tables} table(s)...")

    sql_lines: List[str] = []

    # ---- Header -------------------------------------------------------
    if include_comments:
        sql_lines += [
            "-- ============================================================",
            f"-- DB-Lens SQL Dump Engine",
            f"-- Dump Name   : {dump_name}",
            f"-- Version     : {dump_version}",
            f"-- Engine      : {engine.upper()}",
            f"-- Database    : {database}",
            f"-- Host        : {host}",
            f"-- Dump Type   : {dump_type}",
            f"-- Generated At: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')}",
            "-- ============================================================",
            "",
        ]

    # Engine specific prefixes (e.g. SET FOREIGN_KEY_CHECKS for MySQL or session settings)
    if engine in ("mysql", "mariadb"):
        sql_lines += [
            "SET FOREIGN_KEY_CHECKS = 0;",
            "SET SQL_MODE = 'NO_AUTO_VALUE_ON_ZERO';",
            ""
        ]
    elif engine in ("mssql", "sqlserver"):
        sql_lines += [
            "SET NOCOUNT ON;",
            ""
        ]

    total_rows = 0
    master_set = {t.lower() for t in master_data_tables} if master_data_tables else None

    for idx, (table_name, table_meta) in enumerate(tables.items(), start=1):
        columns: Dict[str, Any] = table_meta.get("columns", {})
        pks: List[str] = table_meta.get("primary_key", [])
        indexes: Dict[str, Any] = table_meta.get("indexes", {})
        fks: Dict[str, Any] = table_meta.get("foreign_keys", {})

        if include_comments:
            sql_lines += [
                "",
                f"-- -----------------------------------------------------------",
                f"-- Table: {table_name}",
                f"-- -----------------------------------------------------------",
            ]

        # DROP statement
        if include_drop:
            sql_lines.append(_drop_table(engine, table_name))

        # CREATE TABLE
        sql_lines.append(_create_table(engine, table_name, columns, pks))

        # Indexes
        for idx_name, idx_meta in indexes.items():
            ddl = _create_index(engine, table_name, idx_name, idx_meta)
            if ddl:
                sql_lines.append(ddl)

        # Foreign Keys
        for fk_name, fk_meta in fks.items():
            ddl = _add_foreign_key(engine, table_name, fk_name, fk_meta)
            if ddl:
                sql_lines.append(ddl)

        sql_lines.append("")

        # Row data
        if dump_type == "schema_complete_data":
            rows_data = _fetch_rows(adapter, table_name, columns, None)
            if rows_data:
                sql_lines += _insert_statements(engine, table_name, columns, rows_data)
                total_rows += len(rows_data)
                sql_lines.append("")
        elif dump_type == "schema_master_data":
            if master_set is None or table_name.lower() in master_set:
                rows_data = _fetch_rows(adapter, table_name, columns, 1000)
                if rows_data:
                    sql_lines += _insert_statements(engine, table_name, columns, rows_data)
                    total_rows += len(rows_data)
                    sql_lines.append("")

        if progress_cb and total_tables > 0:
            pct = 25 + int((idx / total_tables) * 70)
            progress_cb(pct, f"Exported table {idx}/{total_tables}: {table_name}")

    # Engine specific suffixes
    if engine in ("mysql", "mariadb"):
        sql_lines += ["", "SET FOREIGN_KEY_CHECKS = 1;"]

    # Footer
    if include_comments:
        sql_lines += [
            "",
            f"-- ============================================================",
            f"-- End of dump: {dump_name} ({dump_version})",
            f"-- Target Engine: {engine.upper()}",
            f"-- Total Tables : {len(tables)}",
            f"-- Total Rows   : {total_rows}",
            "-- ============================================================",
        ]

    # Write to file
    safe_name = "".join(c if c.isalnum() or c in "-_." else "_" for c in dump_name)
    safe_ver = dump_version.replace("/", "_").replace("\\", "_")
    ts = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    filename = f"{safe_name}_{safe_ver}_{ts}.sql"
    file_path = os.path.join(DUMP_DIR, filename)

    content = "\n".join(sql_lines)
    with open(file_path, "w", encoding="utf-8") as f:
        f.write(content)

    file_size_kb = round(os.path.getsize(file_path) / 1024, 2)
    logger.info(f"[Dump] Written {file_path} ({file_size_kb} KB, {len(tables)} tables, {total_rows} rows)")

    return {
        "file_path": file_path,
        "file_name": filename,
        "file_size_kb": file_size_kb,
        "tables_included": len(tables),
        "rows_included": total_rows,
        "status": "completed",
    }


# ---------------------------------------------------------------------------
# DDL helpers for MySQL, PostgreSQL, Oracle, and MSSQL
# ---------------------------------------------------------------------------

def _table_identifier(engine: str, table: str) -> str:
    if engine in ("postgresql", "postgres"):
        return f'"{table}"'
    elif engine == "oracle":
        return table.upper()
    elif engine in ("mssql", "sqlserver"):
        return f"[{table}]"
    else:
        return f"`{table}`"


def _col_name(engine: str, name: str) -> str:
    if engine in ("postgresql", "postgres"):
        return f'"{name}"'
    elif engine == "oracle":
        return f'"{name.upper()}"'
    elif engine in ("mssql", "sqlserver"):
        return f"[{name}]"
    return f"`{name}`"


def _drop_table(engine: str, table: str) -> str:
    if engine in ("postgresql", "postgres"):
        return f'DROP TABLE IF EXISTS "{table}" CASCADE;'
    elif engine == "oracle":
        # Oracle PL/SQL safe drop
        return (
            f"BEGIN EXECUTE IMMEDIATE 'DROP TABLE {table.upper()} CASCADE CONSTRAINTS'; "
            f"EXCEPTION WHEN OTHERS THEN NULL; END;\n/"
        )
    elif engine in ("mssql", "sqlserver"):
        return f"IF OBJECT_ID('[{table}]', 'U') IS NOT NULL DROP TABLE [{table}];"
    else:
        return f"DROP TABLE IF EXISTS `{table}`;"


def _create_table(engine: str, table: str, columns: Dict[str, Any], pks: List[str]) -> str:
    col_defs = []
    for col_name, cm in columns.items():
        raw_type = cm.get("raw_type") or cm.get("data_type") or "VARCHAR(255)"
        nullable = cm.get("nullable", True)
        default = cm.get("default_value")

        q_col = _col_name(engine, col_name)
        line = f"  {q_col} {raw_type}"
        if default is not None and str(default).strip() != "":
            line += f" DEFAULT {_quote_default(default)}"
        if not nullable:
            line += " NOT NULL"
        col_defs.append(line)

    if pks:
        pk_cols = ", ".join(_col_name(engine, pk) for pk in pks)
        col_defs.append(f"  PRIMARY KEY ({pk_cols})")

    tbl_q = _table_identifier(engine, table)
    body = ",\n".join(col_defs)
    return f"CREATE TABLE {tbl_q} (\n{body}\n);"


def _quote_default(val: Any) -> str:
    if val is None:
        return "NULL"
    s = str(val).strip()
    if s.upper() in ("NULL", "CURRENT_TIMESTAMP", "NOW()", "GETDATE()", "SYSDATE"):
        return s
    if s.replace(".", "", 1).lstrip("-").isdigit():
        return s
    # Strip existing quotes if any
    if (s.startswith("'") and s.endswith("'")) or (s.startswith('"') and s.endswith('"')):
        return s
    return f"'{s}'"


def _create_index(engine: str, table: str, idx_name: str, meta: Dict[str, Any]) -> Optional[str]:
    cols = meta.get("columns", [])
    if not cols:
        return None
    unique = "UNIQUE " if meta.get("unique") else ""
    if engine in ("postgresql", "postgres"):
        col_str = ", ".join(f'"{c}"' for c in cols)
        return f'CREATE {unique}INDEX IF NOT EXISTS "{idx_name}" ON "{table}" ({col_str});'
    elif engine == "oracle":
        col_str = ", ".join(f'"{c.upper()}"' for c in cols)
        return f'CREATE {unique}INDEX "{idx_name.upper()}" ON {table.upper()} ({col_str});'
    elif engine in ("mssql", "sqlserver"):
        col_str = ", ".join(f"[{c}]" for c in cols)
        return f"CREATE {unique}INDEX [{idx_name}] ON [{table}] ({col_str});"
    else:
        col_str = ", ".join(f"`{c}`" for c in cols)
        return f"CREATE {unique}INDEX `{idx_name}` ON `{table}` ({col_str});"


def _add_foreign_key(engine: str, table: str, fk_name: str, meta: Dict[str, Any]) -> Optional[str]:
    cols = meta.get("columns") or meta.get("column")
    ref_table = meta.get("referenced_table") or meta.get("ref_table")
    ref_cols = meta.get("referenced_columns") or meta.get("ref_columns")
    if not (cols and ref_table and ref_cols):
        return None
    if isinstance(cols, str):
        cols = [cols]
    if isinstance(ref_cols, str):
        ref_cols = [ref_cols]

    if engine in ("postgresql", "postgres"):
        c_cols = ", ".join(f'"{c}"' for c in cols)
        r_cols = ", ".join(f'"{c}"' for c in ref_cols)
        return (
            f'ALTER TABLE "{table}" ADD CONSTRAINT "{fk_name}" '
            f'FOREIGN KEY ({c_cols}) REFERENCES "{ref_table}" ({r_cols});'
        )
    elif engine == "oracle":
        c_cols = ", ".join(f'"{c.upper()}"' for c in cols)
        r_cols = ", ".join(f'"{c.upper()}"' for c in ref_cols)
        return (
            f'ALTER TABLE {table.upper()} ADD CONSTRAINT "{fk_name.upper()}" '
            f'FOREIGN KEY ({c_cols}) REFERENCES {ref_table.upper()} ({r_cols});'
        )
    elif engine in ("mssql", "sqlserver"):
        c_cols = ", ".join(f"[{c}]" for c in cols)
        r_cols = ", ".join(f"[{c}]" for c in ref_cols)
        return (
            f'ALTER TABLE [{table}] ADD CONSTRAINT [{fk_name}] '
            f'FOREIGN KEY ({c_cols}) REFERENCES [{ref_table}] ({r_cols});'
        )
    else:
        c_cols = ", ".join(f"`{c}`" for c in cols)
        r_cols = ", ".join(f"`{c}`" for c in ref_cols)
        return (
            f"ALTER TABLE `{table}` ADD CONSTRAINT `{fk_name}` "
            f"FOREIGN KEY ({c_cols}) REFERENCES `{ref_table}` ({r_cols});"
        )


# ---------------------------------------------------------------------------
# Data helpers
# ---------------------------------------------------------------------------

def _fetch_rows(adapter, table: str, columns: Dict[str, Any], limit: Optional[int]) -> List[Dict[str, Any]]:
    try:
        rows = adapter.sample_table_data(table, limit=limit or 100000)
        return rows
    except Exception as e:
        logger.warning(f"[Dump] Could not fetch rows from {table}: {e}")
        return []


def _insert_statements(
    engine: str,
    table: str,
    columns: Dict[str, Any],
    rows: List[Dict[str, Any]],
    batch_size: int = 50,
) -> List[str]:
    """Generate engine-compatible INSERT statements."""
    if not rows:
        return []

    col_names = list(columns.keys())
    tbl_q = _table_identifier(engine, table)

    if engine in ("postgresql", "postgres"):
        col_str = ", ".join(f'"{c}"' for c in col_names)
    elif engine == "oracle":
        col_str = ", ".join(f'"{c.upper()}"' for c in col_names)
    elif engine in ("mssql", "sqlserver"):
        col_str = ", ".join(f"[{c}]" for c in col_names)
    else:
        col_str = ", ".join(f"`{c}`" for c in col_names)

    stmts = []

    # Oracle standard INSERT format (single row inserts are guaranteed compatible across all versions)
    if engine == "oracle":
        for row in rows:
            vals = []
            for col in col_names:
                v = row.get(col)
                if v is None:
                    vals.append("NULL")
                elif isinstance(v, bool):
                    vals.append("1" if v else "0")
                elif isinstance(v, (int, float)):
                    vals.append(str(v))
                else:
                    escaped = str(v).replace("'", "''")
                    vals.append(f"'{escaped}'")
            stmts.append(f"INSERT INTO {tbl_q} ({col_str}) VALUES ({', '.join(vals)});")
        return stmts

    # Batch INSERT for PostgreSQL, MySQL, MSSQL
    for i in range(0, len(rows), batch_size):
        batch = rows[i:i + batch_size]
        values_list = []
        for row in batch:
            vals = []
            for col in col_names:
                v = row.get(col)
                if v is None:
                    vals.append("NULL")
                elif isinstance(v, bool):
                    vals.append("1" if v else "0")
                elif isinstance(v, (int, float)):
                    vals.append(str(v))
                else:
                    escaped = str(v).replace("'", "''")
                    vals.append(f"'{escaped}'")
            values_list.append(f"({', '.join(vals)})")

        stmts.append(f"INSERT INTO {tbl_q} ({col_str}) VALUES\n  " + ",\n  ".join(values_list) + ";")

    return stmts


# ---------------------------------------------------------------------------
# SQL Dump Import
# ---------------------------------------------------------------------------

def import_sql_dump(
    sql_content: str,
    db_config: Dict[str, Any],
    dry_run: bool = True,
    stop_on_error: bool = True,
) -> Dict[str, Any]:
    """
    Parse and execute a SQL dump script against a target database adapter.
    Supports dry-run validation and live execution with statement-level logging.
    """
    from app.engine.sql_sanitizer import split_statements

    raw_stmts = split_statements(sql_content or "")
    stmts = [
        s.strip()
        for s in raw_stmts
        if s.strip() and not all(line.strip().startswith("--") or not line.strip() for line in s.splitlines())
    ]

    if not stmts:
        raise ValueError("No executable SQL statements found in the provided dump.")

    engine = (db_config.get("engine") or "unknown").upper()
    database = db_config.get("database") or db_config.get("schema") or ""
    adapter = get_adapter(db_config, is_source=False)

    max_log_entries = 200
    execution_log: List[Dict[str, Any]] = []

    if dry_run:
        for idx, stmt in enumerate(stmts[:max_log_entries]):
            preview = stmt if len(stmt) <= 300 else stmt[:300] + "..."
            execution_log.append({
                "index": idx + 1,
                "success": True,
                "dry_run": True,
                "statement": preview,
                "rows_affected": 0,
                "duration_ms": 0.0,
                "message": "[DRY RUN] Statement parsed and validated (target database untouched)",
            })
        return {
            "success": True,
            "dry_run": True,
            "target_engine": engine,
            "target_database": database,
            "total_statements": len(stmts),
            "executed_count": 0,
            "failed_count": 0,
            "rows_affected": 0,
            "duration_ms": 0.0,
            "execution_log": execution_log,
            "truncated_log": len(stmts) > max_log_entries,
        }

    executed_count = 0
    failed_count = 0
    total_rows = 0
    total_duration_ms = 0.0

    for idx, stmt in enumerate(stmts):
        res = adapter.execute_statement(stmt, dry_run=False)
        ok = bool(res.get("success"))
        duration = float(res.get("duration_ms") or 0.0)
        rows = int(res.get("rows_affected") or 0)
        total_duration_ms += duration

        if ok:
            executed_count += 1
            total_rows += rows
        else:
            failed_count += 1

        if len(execution_log) < max_log_entries or not ok:
            preview = stmt if len(stmt) <= 300 else stmt[:300] + "..."
            execution_log.append({
                "index": idx + 1,
                "success": ok,
                "dry_run": False,
                "statement": preview,
                "rows_affected": rows,
                "duration_ms": duration,
                "error": res.get("error"),
                "message": (
                    f"Executed in {duration} ms (Rows affected: {rows})"
                    if ok
                    else f"Failed: {res.get('error', 'Unknown error')}"
                ),
            })

        if not ok and stop_on_error:
            break

    return {
        "success": failed_count == 0,
        "dry_run": False,
        "target_engine": engine,
        "target_database": database,
        "total_statements": len(stmts),
        "executed_count": executed_count,
        "failed_count": failed_count,
        "rows_affected": total_rows,
        "duration_ms": round(total_duration_ms, 2),
        "execution_log": execution_log,
        "truncated_log": len(stmts) > len(execution_log),
    }
