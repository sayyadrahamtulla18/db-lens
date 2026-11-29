"""
Canonical Type Mapping & Cross-Database Compatibility Engine.
Uses a data-driven mapping table to support bi-directional translation across
Oracle, PostgreSQL, MySQL, and Microsoft SQL Server (OCP-compliant).
"""

import re
from typing import Tuple, Dict, Any, Optional, Callable, Union

# Canonical type categories:
# INT, BIGINT, SMALLINT, TINYINT, BOOLEAN, DECIMAL, FLOAT, DOUBLE,
# STRING, TEXT, DATE, TIME, TIMESTAMP, JSON, UUID, BINARY

CANONICAL_BASE_MAP: Dict[str, str] = {
    # 32-bit Integers
    "INT": "INT",
    "INTEGER": "INT",
    "INT4": "INT",
    "MEDIUMINT": "INT",
    "SERIAL": "INT",
    # 64-bit Integers
    "BIGINT": "BIGINT",
    "INT8": "BIGINT",
    "BIGSERIAL": "BIGINT",
    "INTEGER8": "BIGINT",
    # 16-bit Integers
    "SMALLINT": "SMALLINT",
    "INT2": "SMALLINT",
    "SMALLSERIAL": "SMALLINT",
    # 8-bit Integers / Flags
    "TINYINT": "TINYINT",
    "INT1": "TINYINT",
    # Booleans
    "BOOL": "BOOLEAN",
    "BOOLEAN": "BOOLEAN",
    "BIT": "BOOLEAN",
    # Decimals
    "DECIMAL": "DECIMAL",
    "NUMERIC": "DECIMAL",
    "MONEY": "DECIMAL",
    "SMALLMONEY": "DECIMAL",
    # Floating Point
    "FLOAT": "FLOAT",
    "REAL": "FLOAT",
    "FLOAT4": "FLOAT",
    "BINARY_FLOAT": "FLOAT",
    "DOUBLE": "DOUBLE",
    "DOUBLE PRECISION": "DOUBLE",
    "FLOAT8": "DOUBLE",
    "BINARY_DOUBLE": "DOUBLE",
    # Strings
    "CHAR": "STRING",
    "NCHAR": "STRING",
    "BPCHAR": "STRING",
    "VARCHAR": "STRING",
    "VARCHAR2": "STRING",
    "NVARCHAR": "STRING",
    "NVARCHAR2": "STRING",
    # Long / Unbounded Text
    "TEXT": "TEXT",
    "LONGTEXT": "TEXT",
    "MEDIUMTEXT": "TEXT",
    "CLOB": "TEXT",
    "NCLOB": "TEXT",
    # Dates & Times
    "DATE": "DATE",
    "TIME": "TIME",
    "TIMETZ": "TIME",
    "TIME WITHOUT TIME ZONE": "TIME",
    "TIME WITH TIME ZONE": "TIME",
    "DATETIME": "TIMESTAMP",
    "DATETIME2": "TIMESTAMP",
    "SMALLDATETIME": "TIMESTAMP",
    "TIMESTAMP": "TIMESTAMP",
    "TIMESTAMPTZ": "TIMESTAMP",
    "TIMESTAMP WITHOUT TIME ZONE": "TIMESTAMP",
    "TIMESTAMP WITH TIME ZONE": "TIMESTAMP",
    "TIMESTAMP WITH LOCAL TIME ZONE": "TIMESTAMP",
    # JSON
    "JSON": "JSON",
    "JSONB": "JSON",
    # UUID
    "UUID": "UUID",
    "UNIQUEIDENTIFIER": "UUID",
    # Binary / LOB
    "BLOB": "BINARY",
    "LONGBLOB": "BINARY",
    "MEDIUMBLOB": "BINARY",
    "TINYBLOB": "BINARY",
    "BYTEA": "BINARY",
    "RAW": "BINARY",
    "LONG RAW": "BINARY",
    "BINARY": "BINARY",
    "VARBINARY": "BINARY",
    "IMAGE": "BINARY",
}

ENGINE_ALIASES: Dict[str, str] = {
    "oracle": "oracle",
    "postgres": "postgresql",
    "postgresql": "postgresql",
    "mysql": "mysql",
    "mssql": "sqlserver",
    "sqlserver": "sqlserver",
}

TypeSpec = Union[str, Callable[[int], str]]

DIALECT_TYPE_TABLE: Dict[str, Dict[str, TypeSpec]] = {
    "oracle": {
        "BOOLEAN": "NUMBER(1)",
        "TINYINT": "NUMBER(3)",
        "SMALLINT": "NUMBER(5)",
        "INT": "NUMBER(10)",
        "BIGINT": "NUMBER(19)",
        "DECIMAL": "NUMBER(12,4)",
        "FLOAT": "BINARY_FLOAT",
        "DOUBLE": "BINARY_DOUBLE",
        "TEXT": "CLOB",
        "STRING": lambda c_len: f"VARCHAR2({c_len})" if c_len <= 4000 else "CLOB",
        "DATE": "DATE",
        "TIME": "TIMESTAMP(6)",
        "TIMESTAMP": "TIMESTAMP(6)",
        "JSON": "CLOB",
        "UUID": "VARCHAR2(36)",
        "BINARY": "BLOB",
    },
    "postgresql": {
        "BOOLEAN": "BOOLEAN",
        "TINYINT": "SMALLINT",
        "SMALLINT": "SMALLINT",
        "INT": "INTEGER",
        "BIGINT": "BIGINT",
        "DECIMAL": "NUMERIC(12,4)",
        "FLOAT": "REAL",
        "DOUBLE": "DOUBLE PRECISION",
        "TEXT": "TEXT",
        "STRING": lambda c_len: f"VARCHAR({min(c_len, 10485760)})",
        "DATE": "DATE",
        "TIME": "TIME",
        "TIMESTAMP": "TIMESTAMP",
        "JSON": "JSONB",
        "UUID": "UUID",
        "BINARY": "BYTEA",
    },
    "sqlserver": {
        "BOOLEAN": "BIT",
        "TINYINT": "TINYINT",
        "SMALLINT": "SMALLINT",
        "INT": "INT",
        "BIGINT": "BIGINT",
        "DECIMAL": "DECIMAL(12,4)",
        "FLOAT": "REAL",
        "DOUBLE": "FLOAT(53)",
        "TEXT": "NVARCHAR(MAX)",
        "STRING": lambda c_len: f"NVARCHAR({c_len})" if c_len <= 4000 else "NVARCHAR(MAX)",
        "DATE": "DATE",
        "TIME": "TIME",
        "TIMESTAMP": "DATETIME2",
        "JSON": "NVARCHAR(MAX)",
        "UUID": "UNIQUEIDENTIFIER",
        "BINARY": "VARBINARY(MAX)",
    },
    "mysql": {
        "BOOLEAN": "TINYINT(1)",
        "TINYINT": "TINYINT",
        "SMALLINT": "SMALLINT",
        "INT": "INT",
        "BIGINT": "BIGINT",
        "DECIMAL": "DECIMAL(12,4)",
        "FLOAT": "FLOAT",
        "DOUBLE": "DOUBLE",
        "TEXT": "LONGTEXT",
        "STRING": lambda c_len: f"VARCHAR({c_len})" if c_len <= 16383 else "TEXT",
        "DATE": "DATE",
        "TIME": "TIME",
        "TIMESTAMP": "DATETIME(6)",
        "JSON": "JSON",
        "UUID": "VARCHAR(36)",
        "BINARY": "LONGBLOB",
    },
}

DEFAULT_STRING_TYPE: Dict[str, str] = {
    "oracle": "VARCHAR2(255)",
    "postgresql": "VARCHAR(255)",
    "sqlserver": "NVARCHAR(255)",
    "mysql": "VARCHAR(255)",
}

NUMERIC_HIERARCHY = ["BOOLEAN", "TINYINT", "SMALLINT", "INT", "BIGINT", "DECIMAL"]
INCOMPATIBLE_DOMAIN_PAIRS = [
    ({"DATE", "TIME", "TIMESTAMP"}, {"INT", "BIGINT", "DECIMAL", "BINARY"}),
    ({"BINARY"}, {"STRING", "INT", "DATE", "JSON"}),
]


def _normalize_oracle_number(
    full_str: str,
    precision: Optional[Any],
    scale: Optional[Any],
) -> str:
    """Disambiguate Oracle NUMBER(p,s) into BOOLEAN, SMALLINT, INT, BIGINT, or DECIMAL."""
    match = re.search(r"NUMBER\s*\(\s*(\d+)\s*(?:,\s*(\d+)\s*)?\)", full_str)
    p = int(match.group(1)) if match else (int(precision) if precision is not None else None)
    s = int(match.group(2)) if (match and match.group(2)) else (int(scale) if scale is not None else None)

    if p == 1 and (s == 0 or s is None):
        return "BOOLEAN"
    if s is not None and s > 0:
        return "DECIMAL"
    if p is not None:
        if p <= 4:
            return "SMALLINT"
        if p <= 10:
            return "INT"
        return "BIGINT"
    return "DECIMAL"


def _parse_char_length(char_len: Any, default: int = 255) -> int:
    """Safely parse positive integer character length with fallback."""
    if char_len is None:
        return default
    try:
        parsed = int(char_len)
        return parsed if parsed > 0 else default
    except (ValueError, TypeError):
        return default


def normalize_type(
    data_type: str,
    raw_type: str = "",
    precision: Optional[Any] = None,
    scale: Optional[Any] = None,
    char_len: Optional[Any] = None,
) -> str:
    """Normalize any database engine column type into a canonical category."""
    raw_str = (raw_type or "").upper().strip()
    dt_str = (data_type or "").upper().strip()
    full_str = f"{dt_str} {raw_str}".strip()

    if "NUMBER" in dt_str or "NUMBER" in raw_str:
        return _normalize_oracle_number(full_str, precision, scale)

    if "TINYINT(1)" in full_str or dt_str in ("BIT", "BOOL", "BOOLEAN"):
        return "BOOLEAN"

    if "(MAX)" in full_str or char_len in (-1, "MAX"):
        return "TEXT"

    cleaned = dt_str.split("(")[0].strip()
    return CANONICAL_BASE_MAP.get(cleaned, cleaned)


def dialect_type(col_meta: Dict[str, Any], tgt_engine: str) -> str:
    """Translate source column metadata into the target engine's native SQL type."""
    engine_key = ENGINE_ALIASES.get((tgt_engine or "mysql").lower().strip(), "mysql")
    canon = normalize_type(
        data_type=col_meta.get("data_type") or "VARCHAR",
        raw_type=col_meta.get("raw_type") or "",
        char_len=col_meta.get("char_length"),
    )
    c_len = _parse_char_length(col_meta.get("char_length"))

    type_spec = DIALECT_TYPE_TABLE[engine_key].get(canon)
    if type_spec is None:
        return DEFAULT_STRING_TYPE[engine_key]
    return type_spec(c_len) if callable(type_spec) else type_spec


def assess_compatibility(
    src_type: str,
    tgt_type: str,
    src_engine: str,
    tgt_engine: str,
    src_len: Any = None,
    tgt_len: Any = None,
    src_raw: str = "",
    tgt_raw: str = "",
) -> Tuple[str, str]:
    """Return (compatibility, explanation) where compatibility is compatible, conversion, or incompatible."""
    src_norm = normalize_type(src_type, raw_type=src_raw, char_len=src_len)
    tgt_norm = normalize_type(tgt_type, raw_type=tgt_raw, char_len=tgt_len)
    src_eng = (src_engine or "").lower()
    tgt_eng = (tgt_engine or "").lower()

    if src_norm == tgt_norm:
        if src_len and tgt_len:
            try:
                s_l, t_l = int(src_len), int(tgt_len)
                if t_l < s_l:
                    return "conversion", f"Target length ({t_l}) is smaller than source ({s_l}). Truncation possible."
            except (ValueError, TypeError):
                pass
        return "compatible", f"Direct semantic compatibility ({src_norm} <-> {tgt_norm})"

    if src_norm in NUMERIC_HIERARCHY and tgt_norm in NUMERIC_HIERARCHY:
        if NUMERIC_HIERARCHY.index(src_norm) <= NUMERIC_HIERARCHY.index(tgt_norm):
            return "compatible", f"Safe numeric precision promotion ({src_norm} -> {tgt_norm})"
        return "conversion", f"Numeric downcast ({src_norm} -> {tgt_norm}); overflow possible"

    if src_norm in ("FLOAT", "DOUBLE") and tgt_norm in ("FLOAT", "DOUBLE", "DECIMAL"):
        return "compatible", f"Floating point numeric compatibility ({src_norm} -> {tgt_norm})"

    if src_norm == "STRING" and tgt_norm == "TEXT":
        return "compatible", "String safely expands to target unbounded text"
    if src_norm == "TEXT" and tgt_norm == "STRING":
        return "conversion", "Unbounded text mapped to target fixed string; truncation possible"

    if src_norm == "JSON" and tgt_norm in ("JSON", "TEXT", "STRING"):
        return "conversion", f"JSON structured data mapped to {tgt_eng.upper()} ({tgt_norm})"

    if src_norm == "UUID" and tgt_norm in ("UUID", "STRING", "BINARY"):
        return "compatible", f"UUID representation ({src_norm} -> {tgt_norm})"

    if src_norm == "BOOLEAN" and tgt_norm in ("TINYINT", "SMALLINT", "INT"):
        return "compatible", "Boolean represented as 0/1 integer"

    for group_a, group_b in INCOMPATIBLE_DOMAIN_PAIRS:
        if (src_norm in group_a and tgt_norm in group_b) or (src_norm in group_b and tgt_norm in group_a):
            return "incompatible", f"Cannot safely map {src_norm} to {tgt_norm} without custom application logic."

    return "conversion", f"Cross-engine mapped from {src_type} ({src_eng}) to {tgt_type} ({tgt_eng})"
