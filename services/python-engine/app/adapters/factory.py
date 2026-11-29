import logging
from typing import Dict, Any
from app.adapters.base import DatabaseAdapter
from app.adapters.mysql_adapter import MySQLAdapter
from app.adapters.postgres_adapter import PostgresAdapter
from app.adapters.oracle_adapter import OracleAdapter
from app.adapters.mssql_adapter import MSSQLAdapter
from app.adapters.demo_adapter import DemoAdapter

logger = logging.getLogger("dblens.factory")

DEMO_HOSTS = {"192.168.12.94", "192.168.0.68", "192.168.0.66", "demo.internal", "mock", "demo"}


def get_adapter(config: Dict[str, Any], is_source: bool = True) -> DatabaseAdapter:
    engine = (config.get("engine") or "mysql").lower()
    host = str(config.get("host") or "").strip()
    is_demo = config.get("demo", False) or host in DEMO_HOSTS

    if is_demo:
        return DemoAdapter(config, is_source=is_source)

    if engine == "mysql":
        return MySQLAdapter(config)
    elif engine in ("postgresql", "postgres"):
        return PostgresAdapter(config)
    elif engine == "oracle":
        return OracleAdapter(config)
    elif engine in ("sqlserver", "mssql"):
        return MSSQLAdapter(config)
    else:
        # Default fallback
        logger.warning(f"Unknown engine '{engine}', defaulting to MySQL adapter")
        return MySQLAdapter(config)

