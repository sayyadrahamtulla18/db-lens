"""
Migration Script Generator (Target-to-Source Alignment)
Generates dialect-aware DDL and DML scripts for Oracle, PostgreSQL, MySQL, and SQL Server.
Classifies each statement as 'safe', 'standard', or 'destructive'.
"""

import re
from typing import Dict, Any, List
from app.engine.type_mapping import dialect_type
from app.engine.sql_sanitizer import get_dialect


def format_sql_value(val: Any) -> str:
    if val is None:
        return "NULL"
    if isinstance(val, (int, float)):
        return str(val)
    if isinstance(val, bool):
        return "1" if val else "0"
    val_str = str(val).replace("'", "''")
    return f"'{val_str}'"


def generate_migration_plan(
    schema_diffs: List[Dict[str, Any]],
    data_diffs: List[Dict[str, Any]],
    target_config: Dict[str, Any]
) -> List[Dict[str, Any]]:
    tgt_engine = (target_config.get("engine") or "oracle").lower()
    tgt_schema = target_config.get("schema") or target_config.get("database") or "NETRAA"
    dialect = get_dialect(tgt_engine)

    statements: List[Dict[str, Any]] = []
    stmt_id = 1

    # 1. Schema Additions & Modifications
    for diff in schema_diffs:
        kind = diff.get("kind")
        status = diff.get("status")
        obj_name = diff.get("object")

        if kind == "table" and status == "missing":
            # Missing table on Target -> CREATE TABLE
            table_info = diff.get("source_table_meta", {})
            columns_def = []
            for col_name, col_meta in table_info.get("columns", {}).items():
                col_type = dialect_type(col_meta, tgt_engine)
                nullable = "" if col_meta.get("nullable") else " NOT NULL"
                is_pk = " PRIMARY KEY" if col_meta.get("is_pk") else ""
                columns_def.append(f"  {col_name} {col_type}{nullable}{is_pk}")

            cols_str = ",\n".join(columns_def) or "  ID NUMBER(19) PRIMARY KEY"
            sql = f"CREATE TABLE {tgt_schema}.{obj_name} (\n{cols_str}\n);"

            statements.append({
                "id": stmt_id,
                "level": "safe",
                "category": "table",
                "object": obj_name,
                "title": f"Create table {obj_name}",
                "description": f"Create missing table in target dialect ({tgt_engine.upper()})",
                "sql": sql,
                "selected": True
            })
            stmt_id += 1

        elif kind == "table" and status == "extra":
            # Extra table on Target -> DROP TABLE (Destructive)
            sql = dialect.format_drop_table(tgt_schema, obj_name)
            statements.append({
                "id": stmt_id,
                "level": "destructive",
                "category": "table",
                "object": obj_name,
                "title": f"Drop extra table {obj_name}",
                "description": "Remove table that exists on target but not on source",
                "sql": sql,
                "selected": False
            })
            stmt_id += 1

        elif kind == "column" and status == "missing":
            # Missing column on Target -> ADD COLUMN
            table_name = obj_name.split(".")[0]
            col_name = obj_name.split(".")[1] if "." in obj_name else obj_name
            col_type = dialect_type(diff.get("col_meta", {}), tgt_engine)
            sql = dialect.format_add_column(tgt_schema, table_name, col_name, col_type)

            statements.append({
                "id": stmt_id,
                "level": "safe",
                "category": "column",
                "object": obj_name,
                "title": f"Add column {col_name} to {table_name}",
                "description": "Add missing column to target table",
                "sql": sql,
                "selected": True
            })
            stmt_id += 1

        elif kind == "column" and status == "modified":
            # Modified column -> ALTER/MODIFY COLUMN
            table_name = obj_name.split(".")[0]
            col_name = obj_name.split(".")[1] if "." in obj_name else obj_name
            col_type = dialect_type(diff.get("col_meta", {}), tgt_engine)
            sql = dialect.format_modify_column(tgt_schema, table_name, col_name, col_type)

            statements.append({
                "id": stmt_id,
                "level": "standard",
                "category": "column",
                "object": obj_name,
                "title": f"Modify column {col_name} on {table_name}",
                "description": "Align column datatype and precision",
                "sql": sql,
                "selected": True
            })
            stmt_id += 1

        elif kind == "index" and status == "missing":
            clean_idx = obj_name.split(".")[-1]
            sql = diff.get("statement")
            if sql:
                sql = re.sub(rf"^(CREATE\s+(?:UNIQUE\s+)?INDEX\s+){re.escape(tgt_schema)}\.", r"\1", sql, flags=re.IGNORECASE)
            else:
                sql = dialect.format_create_index(tgt_schema, "RUAMBOT_ALERTS", clean_idx, "CREATED_TIME")
            statements.append({
                "id": stmt_id,
                "level": "safe",
                "category": "index",
                "object": clean_idx,
                "title": f"Create index {clean_idx}",
                "description": "Create missing performance index on target",
                "sql": sql,
                "selected": True
            })
            stmt_id += 1

        elif kind == "fk" and status == "missing":
            clean_fk = obj_name.split(".")[-1]
            sql = diff.get("statement") or f"ALTER TABLE {tgt_schema}.SUB_FEATURE_MASTER ADD CONSTRAINT {clean_fk} FOREIGN KEY (FEATURE_ID) REFERENCES {tgt_schema}.FEATURE_MASTER(ID);"
            statements.append({
                "id": stmt_id,
                "level": "safe",
                "category": "fk",
                "object": clean_fk,
                "title": f"Add foreign key {clean_fk}",
                "description": "Create missing relational constraint on target",
                "sql": sql,
                "selected": True
            })
            stmt_id += 1

    # 2. Data Alignment (DML)
    for d_diff in data_diffs:
        table = d_diff.get("table")
        violation = d_diff.get("violation")
        sql = d_diff.get("statement")

        if violation == "missing_on_target" and sql:
            statements.append({
                "id": stmt_id,
                "level": "safe",
                "category": "data",
                "object": f"{table} ({d_diff.get('identity', '')})",
                "title": f"Insert missing row in {table}",
                "description": "Insert missing record from source into target",
                "sql": sql,
                "selected": True
            })
            stmt_id += 1

        elif violation == "modified" and sql:
            statements.append({
                "id": stmt_id,
                "level": "standard",
                "category": "data",
                "object": f"{table} ({d_diff.get('identity', '')})",
                "title": f"Update modified row in {table}",
                "description": "Synchronize modified field values to target",
                "sql": sql,
                "selected": True
            })
            stmt_id += 1

        elif violation == "extra_on_target" and sql:
            statements.append({
                "id": stmt_id,
                "level": "destructive",
                "category": "data",
                "object": f"{table} ({d_diff.get('identity', '')})",
                "title": f"Delete extra row in {table}",
                "description": "Purge unmapped record found on target only",
                "sql": sql,
                "selected": False
            })
            stmt_id += 1

    return statements

