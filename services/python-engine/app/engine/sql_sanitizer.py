"""
SQL Statement Sanitizer & Dialect Strategy Registry.
Applies the Strategy Pattern to normalize, format, and adapt DDL/DML statements
for MySQL, PostgreSQL, Oracle, and Microsoft SQL Server.
"""

from abc import ABC, abstractmethod
import re
from typing import List, Dict

# Matches schema-qualified index names: CREATE [UNIQUE] INDEX [IF NOT EXISTS] schema.idx ON ...
_INDEX_SCHEMA_RE = re.compile(
    r'^(CREATE\s+(?:UNIQUE\s+)?INDEX\s+(?:CONCURRENTLY\s+)?(?:IF\s+NOT\s+EXISTS\s+)?)'
    r'(?:[`"\[]?\w+[`"\]]?\s*\.\s*)([`"\[]?\w+[`"\]]?\s+ON\s+.*)$',
    re.IGNORECASE,
)

_MODIFY_COL_RE = re.compile(
    r'^ALTER\s+TABLE\s+([^\s]+)\s+MODIFY\s+(?:COLUMN\s+)?([^\s]+)\s+([^;]+)$',
    re.IGNORECASE,
)

_ALTER_TYPE_RE = re.compile(
    r'^ALTER\s+TABLE\s+([^\s]+)\s+ALTER\s+(?:COLUMN\s+)?([^\s]+)\s+TYPE\s+([^;]+)$',
    re.IGNORECASE,
)

_ADD_COL_RE = re.compile(
    r'^ALTER\s+TABLE\s+([^\s]+)\s+ADD\s+(?:COLUMN\s+)?([^\s]+)\s+([^;]+)$',
    re.IGNORECASE,
)


def _strip_index_schema(sql: str) -> str:
    """Remove schema qualification from index name (required by MySQL, Postgres, MSSQL)."""
    return _INDEX_SCHEMA_RE.sub(r'\1\2', sql)


def _strip_trailing_semicolon(sql: str, keep_plsql: bool = False) -> str:
    """Remove trailing semicolon when database driver expects single statement without terminator."""
    cleaned = sql.strip()
    if cleaned.endswith(";"):
        if keep_plsql and cleaned.upper().endswith("END;"):
            return cleaned
        return cleaned[:-1].strip()
    return cleaned


class DialectStrategy(ABC):
    """Abstract base strategy for engine-specific DDL formatting and sanitization."""

    @abstractmethod
    def format_add_column(self, schema: str, table: str, column: str, col_type: str) -> str:
        """Build an ADD COLUMN DDL statement."""

    @abstractmethod
    def format_modify_column(self, schema: str, table: str, column: str, col_type: str) -> str:
        """Build a MODIFY/ALTER COLUMN DDL statement."""

    def format_drop_table(self, schema: str, table: str) -> str:
        """Build a DROP TABLE DDL statement."""
        return f"DROP TABLE {schema}.{table};"

    def format_create_index(self, schema: str, table: str, index_name: str, columns: str) -> str:
        """Build a CREATE INDEX DDL statement with bare index name."""
        clean_idx = index_name.split(".")[-1]
        return f"CREATE INDEX {clean_idx} ON {schema}.{table}({columns});"

    @abstractmethod
    def sanitize(self, sql: str) -> str:
        """Normalize incoming SQL statements to match target engine rules."""


class MySQLDialect(DialectStrategy):
    """MySQL 8.x dialect strategy."""

    def format_add_column(self, schema: str, table: str, column: str, col_type: str) -> str:
        return f"ALTER TABLE {schema}.{table} ADD COLUMN {column} {col_type};"

    def format_modify_column(self, schema: str, table: str, column: str, col_type: str) -> str:
        return f"ALTER TABLE {schema}.{table} MODIFY COLUMN {column} {col_type};"

    def sanitize(self, sql: str) -> str:
        clean = _strip_index_schema(sql.strip())
        m_alter = _ALTER_TYPE_RE.match(clean.rstrip(";"))
        if m_alter:
            tbl, col, dtype = m_alter.groups()
            clean = f"ALTER TABLE {tbl} MODIFY COLUMN {col} {dtype.strip()}"
        return _strip_trailing_semicolon(clean)


class PostgresDialect(DialectStrategy):
    """PostgreSQL dialect strategy."""

    def format_add_column(self, schema: str, table: str, column: str, col_type: str) -> str:
        return f"ALTER TABLE {schema}.{table} ADD COLUMN {column} {col_type};"

    def format_modify_column(self, schema: str, table: str, column: str, col_type: str) -> str:
        return f"ALTER TABLE {schema}.{table} ALTER COLUMN {column} TYPE {col_type};"

    def format_drop_table(self, schema: str, table: str) -> str:
        return f"DROP TABLE {schema}.{table} CASCADE;"

    def sanitize(self, sql: str) -> str:
        clean = _strip_index_schema(sql.strip())
        m_mod = _MODIFY_COL_RE.match(clean.rstrip(";"))
        if m_mod:
            tbl, col, dtype = m_mod.groups()
            clean = f"ALTER TABLE {tbl} ALTER COLUMN {col} TYPE {dtype.strip()}"
        return clean


class OracleDialect(DialectStrategy):
    """Oracle Database dialect strategy."""

    def format_add_column(self, schema: str, table: str, column: str, col_type: str) -> str:
        return f"ALTER TABLE {schema}.{table} ADD ({column} {col_type});"

    def format_modify_column(self, schema: str, table: str, column: str, col_type: str) -> str:
        return f"ALTER TABLE {schema}.{table} MODIFY ({column} {col_type});"

    def format_drop_table(self, schema: str, table: str) -> str:
        return f"DROP TABLE {schema}.{table} CASCADE CONSTRAINTS;"

    def sanitize(self, sql: str) -> str:
        clean = _strip_index_schema(sql.strip())
        body = clean.rstrip(";")

        for pattern, verb in ((_MODIFY_COL_RE, "MODIFY"), (_ALTER_TYPE_RE, "MODIFY"), (_ADD_COL_RE, "ADD")):
            match = pattern.match(body)
            if match:
                tbl, col, dtype = match.groups()
                clean = f"ALTER TABLE {tbl} {verb} ({col} {dtype.strip()})"
                break

        return _strip_trailing_semicolon(clean, keep_plsql=True)


class MSSQLDialect(DialectStrategy):
    """Microsoft SQL Server dialect strategy."""

    def format_add_column(self, schema: str, table: str, column: str, col_type: str) -> str:
        return f"ALTER TABLE {schema}.{table} ADD {column} {col_type};"

    def format_modify_column(self, schema: str, table: str, column: str, col_type: str) -> str:
        return f"ALTER TABLE {schema}.{table} ALTER COLUMN {column} {col_type};"

    def sanitize(self, sql: str) -> str:
        clean = _strip_index_schema(sql.strip())
        body = clean.rstrip(";")

        for pattern in (_MODIFY_COL_RE, _ALTER_TYPE_RE):
            match = pattern.match(body)
            if match:
                tbl, col, dtype = match.groups()
                clean = f"ALTER TABLE {tbl} ALTER COLUMN {col} {dtype.strip()}"
                break
        else:
            m_add = _ADD_COL_RE.match(body)
            if m_add:
                tbl, col, dtype = m_add.groups()
                clean = f"ALTER TABLE {tbl} ADD {col} {dtype.strip()}"

        return _strip_trailing_semicolon(clean)


_MYSQL_DIALECT = MySQLDialect()
_POSTGRES_DIALECT = PostgresDialect()
_ORACLE_DIALECT = OracleDialect()
_MSSQL_DIALECT = MSSQLDialect()

DIALECT_REGISTRY: Dict[str, DialectStrategy] = {
    "mysql": _MYSQL_DIALECT,
    "postgresql": _POSTGRES_DIALECT,
    "postgres": _POSTGRES_DIALECT,
    "oracle": _ORACLE_DIALECT,
    "sqlserver": _MSSQL_DIALECT,
    "mssql": _MSSQL_DIALECT,
}


def get_dialect(engine: str) -> DialectStrategy:
    """Resolve the DialectStrategy for a given engine identifier."""
    return DIALECT_REGISTRY.get((engine or "mysql").lower().strip(), _MYSQL_DIALECT)


def sanitize_statement(sql: str, target_engine: str) -> str:
    """Transform a SQL statement to match target database syntax rules."""
    if not sql:
        return ""
    return get_dialect(target_engine).sanitize(sql)


def split_statements(sql: str) -> List[str]:
    """
    Safely split a SQL script into individual executable statements,
    respecting string literals, quoted identifiers, and line/block comments.
    """
    statements: List[str] = []
    current: List[str] = []
    in_single_quote = False
    in_double_quote = False
    in_block_comment = False
    in_line_comment = False
    i = 0
    n = len(sql)

    while i < n:
        c = sql[i]
        c_next = sql[i + 1] if i + 1 < n else ""

        if in_line_comment:
            if c == "\n":
                in_line_comment = False
            i += 1
            continue

        if in_block_comment:
            if c == "*" and c_next == "/":
                in_block_comment = False
                i += 2
                continue
            i += 1
            continue

        if not in_single_quote and not in_double_quote:
            if c == "-" and c_next == "-":
                in_line_comment = True
                i += 2
                continue
            if c == "/" and c_next == "*":
                in_block_comment = True
                i += 2
                continue

        if c == "'" and not in_double_quote:
            if in_single_quote and c_next == "'":
                current.append("''")
                i += 2
                continue
            in_single_quote = not in_single_quote
            current.append(c)
            i += 1
            continue

        if c == '"' and not in_single_quote:
            in_double_quote = not in_double_quote
            current.append(c)
            i += 1
            continue

        if c == ";" and not in_single_quote and not in_double_quote:
            stmt = "".join(current).strip()
            if stmt:
                statements.append(stmt)
            current = []
            i += 1
            continue

        current.append(c)
        i += 1

    last_stmt = "".join(current).strip()
    if last_stmt:
        statements.append(last_stmt)

    return statements
