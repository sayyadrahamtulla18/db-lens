import time
import logging
from typing import Dict, Any, List, Optional
from app.adapters.base import DatabaseAdapter
from app.engine.type_mapping import assess_compatibility, normalize_type, dialect_type
from app.engine.sql_sanitizer import get_dialect
from app.engine.migration_generator import generate_migration_plan, format_sql_value

logger = logging.getLogger("dblens.comparator")


class DatabaseComparator:
    def __init__(self, source_adapter: DatabaseAdapter, target_adapter: DatabaseAdapter):
        self.source = source_adapter
        self.target = target_adapter

    def compare(
        self,
        scan_type: str = "schema",
        selected_tables: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        start_time = time.perf_counter()

        # Step 1: Introspect Schema
        src_tables_all = self.source.get_tables()
        tgt_tables_all = self.target.get_tables()

        if scan_type == "master_data" and selected_tables:
            tables_in_scope = [t for t in src_tables_all if t in selected_tables]
        else:
            tables_in_scope = src_tables_all

        src_meta = self.source.get_schema_metadata(tables_in_scope)
        tgt_meta = self.target.get_schema_metadata(tables_in_scope if scan_type == "master_data" else None)

        src_tables = src_meta.get("tables", {})
        tgt_tables = tgt_meta.get("tables", {})

        schema_diffs: List[Dict[str, Any]] = []
        diff_id = 1

        # 1. Compare Tables
        for t_name, t_meta in src_tables.items():
            if t_name not in tgt_tables:
                col_count = len(t_meta.get("columns", {}))
                schema_diffs.append({
                    "id": diff_id,
                    "kind": "table",
                    "object": t_name,
                    "subtitle": f"{self.source.schema} · {col_count} columns",
                    "status": "missing",
                    "compat": "compatible",
                    "source_attr": f"Table exists in {self.source.engine.upper()} · {col_count} columns",
                    "target_attr": f"Not found in {self.target.engine.upper()} schema",
                    "source_table_meta": t_meta,
                    "statement": f"CREATE TABLE {self.target.schema}.{t_name} (...);"
                })
                diff_id += 1

        for t_name, t_meta in tgt_tables.items():
            if t_name not in src_tables:
                col_count = len(t_meta.get("columns", {}))
                schema_diffs.append({
                    "id": diff_id,
                    "kind": "table",
                    "object": t_name,
                    "subtitle": f"{self.target.schema} · unmapped target table",
                    "status": "extra",
                    "compat": "compatible",
                    "source_attr": f"Not found in {self.source.engine.upper()} source",
                    "target_attr": f"Table exists in {self.target.engine.upper()} · {col_count} columns",
                    "statement": f"DROP TABLE {self.target.schema}.{t_name};"
                })
                diff_id += 1

        # 2. Compare Columns, Indexes, FKs for Matching Tables
        common_tables = [t for t in src_tables.keys() if t in tgt_tables]
        for t_name in common_tables:
            src_t = src_tables[t_name]
            tgt_t = tgt_tables[t_name]

            src_cols = src_t.get("columns", {})
            tgt_cols = tgt_t.get("columns", {})

            tgt_eng = (self.target.engine or "mysql").lower()
            dialect = get_dialect(tgt_eng)
            # Missing columns on target
            for c_name, c_meta in src_cols.items():
                if c_name not in tgt_cols:
                    col_t = dialect_type(c_meta, tgt_eng)
                    add_stmt = dialect.format_add_column(self.target.schema, t_name, c_name, col_t)

                    schema_diffs.append({
                        "id": diff_id,
                        "kind": "column",
                        "object": f"{t_name}.{c_name}",
                        "subtitle": "Missing column on target",
                        "status": "missing",
                        "compat": "compatible",
                        "source_attr": f"{c_meta.get('raw_type', c_meta.get('data_type'))} · {'NULL' if c_meta.get('nullable') else 'NOT NULL'}",
                        "target_attr": "Column not present in target table",
                        "col_meta": c_meta,
                        "statement": add_stmt
                    })
                    diff_id += 1
                else:
                    # Check modifications
                    t_col = tgt_cols[c_name]
                    compat, explanation = assess_compatibility(
                        src_type=c_meta.get("data_type", ""),
                        tgt_type=t_col.get("data_type", ""),
                        src_engine=self.source.engine,
                        tgt_engine=self.target.engine,
                        src_len=c_meta.get("char_length"),
                        tgt_len=t_col.get("char_length"),
                        src_raw=c_meta.get("raw_type", ""),
                        tgt_raw=t_col.get("raw_type", "")
                    )

                    src_norm = normalize_type(c_meta.get("data_type", ""), raw_type=c_meta.get("raw_type", ""), char_len=c_meta.get("char_length"))
                    tgt_norm = normalize_type(t_col.get("data_type", ""), raw_type=t_col.get("raw_type", ""), char_len=t_col.get("char_length"))
                    type_mismatch = (src_norm != tgt_norm)
                    null_mismatch = c_meta.get("nullable") != t_col.get("nullable")

                    if type_mismatch or null_mismatch:
                        src_desc = f"{c_meta.get('raw_type', c_meta.get('data_type'))} · {'NULL' if c_meta.get('nullable') else 'NOT NULL'}"
                        if c_meta.get("default_value"):
                            src_desc += f" · DEFAULT {c_meta.get('default_value')}"

                        tgt_desc = f"{t_col.get('raw_type', t_col.get('data_type'))} · {'NULL' if t_col.get('nullable') else 'NOT NULL'}"
                        if t_col.get("default_value"):
                            tgt_desc += f" · DEFAULT {t_col.get('default_value')}"

                        col_t = dialect_type(c_meta, tgt_eng)
                        mod_stmt = dialect.format_modify_column(self.target.schema, t_name, c_name, col_t)

                        schema_diffs.append({
                            "id": diff_id,
                            "kind": "column",
                            "object": f"{t_name}.{c_name}",
                            "subtitle": explanation,
                            "status": "modified",
                            "compat": compat,
                            "source_attr": src_desc,
                            "target_attr": tgt_desc,
                            "col_meta": c_meta,
                            "statement": mod_stmt
                        })
                        diff_id += 1

            # Extra columns on target
            for c_name, c_meta in tgt_cols.items():
                if c_name not in src_cols:
                    schema_diffs.append({
                        "id": diff_id,
                        "kind": "column",
                        "object": f"{t_name}.{c_name}",
                        "subtitle": "Column exists only on target",
                        "status": "extra",
                        "compat": "compatible",
                        "source_attr": "Column not present in source",
                        "target_attr": f"{c_meta.get('raw_type', c_meta.get('data_type'))}",
                        "col_meta": c_meta,
                        "statement": f"-- Extra column {c_name} on target"
                    })
                    diff_id += 1

            # Indexes
            src_idx = src_t.get("indexes", {})
            tgt_idx = tgt_t.get("indexes", {})
            for idx_name, idx_meta in src_idx.items():
                if idx_name not in tgt_idx:
                    cols_str = ", ".join(idx_meta.get("columns", []))
                    clean_idx = idx_name.split(".")[-1]
                    schema_diffs.append({
                        "id": diff_id,
                        "kind": "index",
                        "object": clean_idx,
                        "subtitle": f"{t_name}({cols_str})",
                        "status": "missing",
                        "compat": "compatible",
                        "source_attr": f"Index on {cols_str}",
                        "target_attr": "Index missing on target",
                        "statement": f"CREATE INDEX {clean_idx} ON {self.target.schema}.{t_name}({cols_str});"
                    })
                    diff_id += 1

            # Foreign Keys
            src_fks = src_t.get("foreign_keys", {})
            tgt_fks = tgt_t.get("foreign_keys", {})
            for fk_name, fk_meta in src_fks.items():
                if fk_name not in tgt_fks:
                    clean_fk = fk_name.split(".")[-1]
                    ref_col = fk_meta.get("ref_column") or "id"
                    schema_diffs.append({
                        "id": diff_id,
                        "kind": "fk",
                        "object": clean_fk,
                        "subtitle": f"{t_name}.{fk_meta.get('column')} -> {fk_meta.get('ref_table')}.{ref_col}",
                        "status": "missing",
                        "compat": "compatible",
                        "source_attr": f"FOREIGN KEY ({fk_meta.get('column')}) REFERENCES {fk_meta.get('ref_table')}",
                        "target_attr": "Constraint not found on Target",
                        "statement": f"ALTER TABLE {self.target.schema}.{t_name} ADD CONSTRAINT {clean_fk} FOREIGN KEY ({fk_meta.get('column')}) REFERENCES {self.target.schema}.{fk_meta.get('ref_table')}({ref_col});"
                    })
                    diff_id += 1

        # Step 2: Data Comparison (if scan_type is 'master_data' or 'full')
        data_diffs: List[Dict[str, Any]] = []
        data_diff_id = 1
        rows_scanned = 0

        if scan_type in ("master_data", "full"):
            target_data_tables = common_tables
            if scan_type == "master_data" and selected_tables:
                target_data_tables = [t for t in common_tables if t in selected_tables]

            for tbl in target_data_tables:
                src_cnt = self.source.get_row_count(tbl)
                tgt_cnt = self.target.get_row_count(tbl)
                rows_scanned += src_cnt

                src_sample = self.source.sample_table_data(tbl, limit=100)
                tgt_sample = self.target.sample_table_data(tbl, limit=100)

                pk_cols = src_tables[tbl].get("primary_key", ["ID"])
                pk_col = pk_cols[0] if pk_cols else "ID"

                src_by_pk = {str(r.get(pk_col, r.get(pk_col.lower(), ""))): r for r in src_sample if r.get(pk_col) is not None or r.get(pk_col.lower()) is not None}
                tgt_by_pk = {str(r.get(pk_col, r.get(pk_col.lower(), ""))): r for r in tgt_sample if r.get(pk_col) is not None or r.get(pk_col.lower()) is not None}

                # Missing on target
                for pk_val, s_row in src_by_pk.items():
                    if pk_val not in tgt_by_pk:
                        cols_list = list(s_row.keys())
                        vals_list = [format_sql_value(s_row[k]) for k in cols_list]
                        sql = f"INSERT INTO {self.target.schema}.{tbl} ({', '.join(cols_list)}) VALUES ({', '.join(vals_list)});"
                        data_diffs.append({
                            "id": data_diff_id,
                            "table": tbl,
                            "identity": f"{pk_col} = {pk_val}",
                            "violation": "missing_on_target",
                            "columns_diff": {
                                "ROW": {"source": "Row present in Source", "target": "Missing in Target"}
                            },
                            "statement": sql
                        })
                        data_diff_id += 1
                    else:
                        # Compare columns
                        t_row = tgt_by_pk[pk_val]
                        col_diffs = {}
                        set_clauses = []
                        for col_k, s_val in s_row.items():
                            t_val = t_row.get(col_k) if col_k in t_row else t_row.get(col_k.upper(), t_row.get(col_k.lower()))
                            s_str = str(s_val) if s_val is not None else ""
                            t_str = str(t_val) if t_val is not None else ""
                            if s_str != t_str:
                                col_diffs[col_k] = {"source": s_str, "target": t_str}
                                set_clauses.append(f"{col_k} = {format_sql_value(s_val)}")

                        if col_diffs:
                            sql = f"UPDATE {self.target.schema}.{tbl} SET {', '.join(set_clauses)} WHERE {pk_col} = {format_sql_value(pk_val)};"
                            data_diffs.append({
                                "id": data_diff_id,
                                "table": tbl,
                                "identity": f"{pk_col} = {pk_val}",
                                "violation": "modified",
                                "columns_diff": col_diffs,
                                "statement": sql
                            })
                            data_diff_id += 1

                # Extra on target
                for pk_val, t_row in tgt_by_pk.items():
                    if pk_val not in src_by_pk:
                        sql = f"DELETE FROM {self.target.schema}.{tbl} WHERE {pk_col} = {format_sql_value(pk_val)};"
                        data_diffs.append({
                            "id": data_diff_id,
                            "table": tbl,
                            "identity": f"{pk_col} = {pk_val}",
                            "violation": "extra_on_target",
                            "columns_diff": {
                                "ROW": {"source": "Not in Source", "target": "Extra row on Target"}
                            },
                            "statement": sql
                        })
                        data_diff_id += 1

        duration = round((time.perf_counter() - start_time) * 1000, 2)

        # Step 3: Migration Plan Generation
        target_cfg = {
            "engine": self.target.engine,
            "database": self.target.database,
            "schema": self.target.schema
        }
        migration_statements = generate_migration_plan(schema_diffs, data_diffs, target_cfg)

        # Step 4: Summary Metrics
        missing_tables = sum(1 for d in schema_diffs if d["kind"] == "table" and d["status"] == "missing")
        extra_tables = sum(1 for d in schema_diffs if d["kind"] == "table" and d["status"] == "extra")
        missing_columns = sum(1 for d in schema_diffs if d["kind"] == "column" and d["status"] == "missing")
        extra_columns = sum(1 for d in schema_diffs if d["kind"] == "column" and d["status"] == "extra")
        modified_columns = sum(1 for d in schema_diffs if d["kind"] == "column" and d["status"] == "modified")
        index_diffs = sum(1 for d in schema_diffs if d["kind"] == "index")
        fk_diffs = sum(1 for d in schema_diffs if d["kind"] == "fk")

        status_result = "drift_detected" if (len(schema_diffs) > 0 or len(data_diffs) > 0) else "success"

        metrics = {
            "total_tables": len(src_tables_all),
            "schema_diff_count": len(schema_diffs),
            "data_mismatch_count": len(data_diffs),
            "rows_scanned": rows_scanned,
            "missing_tables": missing_tables,
            "extra_tables": extra_tables,
            "missing_columns": missing_columns,
            "extra_columns": extra_columns,
            "modified_columns": modified_columns,
            "type_mismatches": modified_columns,
            "index_diffs": index_diffs,
            "fk_diffs": fk_diffs,
            "constraint_diffs": 0,
            "duration_ms": duration
        }

        return {
            "scan_type": scan_type,
            "status": status_result,
            "metrics": metrics,
            "schema_diffs": schema_diffs,
            "data_diffs": data_diffs,
            "migration_statements": migration_statements
        }

