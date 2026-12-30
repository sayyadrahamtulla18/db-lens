"""
PostgreSQL Datastore Layer for DB-Lens Python Engine.
Shares the primary PostgreSQL instance (dblens) with Spring Boot Core Backend.
"""
import json
import logging
import threading
from contextlib import contextmanager
from typing import Optional

import bcrypt
import psycopg2
from psycopg2.extras import RealDictCursor
from psycopg2.pool import ThreadedConnectionPool

from app.config import (
    DATABASE_URL,
    DEFAULT_ADMIN_EMAIL,
    DEFAULT_ADMIN_PASSWORD,
    DEFAULT_ADMIN_USER,
    SEED_SAMPLE_DATA,
)

logger = logging.getLogger("dblens.database")

_pool_lock = threading.Lock()
_pool: Optional[ThreadedConnectionPool] = None


def _get_pool() -> ThreadedConnectionPool:
    global _pool
    if _pool is None:
        with _pool_lock:
            if _pool is None:
                _pool = ThreadedConnectionPool(
                    minconn=1,
                    maxconn=10,
                    dsn=DATABASE_URL,
                    cursor_factory=RealDictCursor,
                )
    return _pool


@contextmanager
def get_db():
    pool = _get_pool()
    conn = pool.getconn()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        pool.putconn(conn)


def is_postgres_available() -> bool:
    try:
        with get_db() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
        return True
    except Exception:
        return False


def init_db():
    with get_db() as conn:
        cursor = conn.cursor()

        # Users Table (shared schema with Spring Boot UserEntity)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id BIGSERIAL PRIMARY KEY,
                username VARCHAR(50) UNIQUE NOT NULL,
                email VARCHAR(255) UNIQUE NOT NULL,
                hashed_password VARCHAR(255) NOT NULL,
                role VARCHAR(30) NOT NULL DEFAULT 'user',
                custom_permissions TEXT,
                allowed_project_ids TEXT,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            );
        """)
        cursor.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS custom_permissions TEXT;")
        cursor.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS allowed_project_ids TEXT;")
        cursor.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS display_name VARCHAR(100);")
        cursor.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS avatar_url TEXT;")
        cursor.execute("UPDATE users SET role = 'user' WHERE LOWER(role) NOT IN ('admin', 'user');")

        # Projects Table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS projects (
                id BIGSERIAL PRIMARY KEY,
                user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                name VARCHAR(200) NOT NULL,
                description TEXT,
                client VARCHAR(200),
                tags TEXT,
                source_config TEXT NOT NULL,
                target_config TEXT NOT NULL,
                db_pairs TEXT,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            );
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_projects_user_id ON projects(user_id);")

        # Project Members (Per-Project Group RBAC)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS project_members (
                id BIGSERIAL PRIMARY KEY,
                project_id BIGINT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                project_role VARCHAR(30) NOT NULL DEFAULT 'viewer',
                permissions TEXT,
                invited_by BIGINT REFERENCES users(id) ON DELETE SET NULL,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                UNIQUE (project_id, user_id)
            );
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_project_members_project_id ON project_members(project_id);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_project_members_user_id ON project_members(user_id);")

        # Project Team Chat & Activity Messages
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS project_messages (
                id BIGSERIAL PRIMARY KEY,
                project_id BIGINT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                sender_id BIGINT REFERENCES users(id) ON DELETE SET NULL,
                message_type VARCHAR(20) NOT NULL DEFAULT 'text',
                body TEXT,
                attachment_name VARCHAR(255),
                attachment_path TEXT,
                attachment_size_bytes BIGINT,
                attachment_mime VARCHAR(120),
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            );
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_project_messages_project_id ON project_messages(project_id, id DESC);")

        # Individual 1-on-1 Direct Messages
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS direct_messages (
                id BIGSERIAL PRIMARY KEY,
                sender_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                recipient_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                message_type VARCHAR(20) NOT NULL DEFAULT 'text',
                body TEXT,
                attachment_name VARCHAR(255),
                attachment_path TEXT,
                attachment_size_bytes BIGINT,
                attachment_mime VARCHAR(120),
                is_read BOOLEAN NOT NULL DEFAULT FALSE,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            );
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_direct_messages_pair ON direct_messages(sender_id, recipient_id, id DESC);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_direct_messages_unread ON direct_messages(recipient_id, is_read);")

        # User Notifications (Project Events + Project Join/Invite Requests)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS user_notifications (
                id BIGSERIAL PRIMARY KEY,
                user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                project_id BIGINT REFERENCES projects(id) ON DELETE CASCADE,
                kind VARCHAR(30) NOT NULL DEFAULT 'project_event',
                title VARCHAR(200) NOT NULL,
                message TEXT NOT NULL,
                status VARCHAR(20) NOT NULL DEFAULT 'info',
                task_key VARCHAR(120),
                progress INTEGER NOT NULL DEFAULT 100,
                duration_ms DOUBLE PRECISION,
                is_read BOOLEAN NOT NULL DEFAULT FALSE,
                route VARCHAR(255),
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            );
        """)
        cursor.execute("ALTER TABLE user_notifications ADD COLUMN IF NOT EXISTS task_key VARCHAR(120);")
        cursor.execute("ALTER TABLE user_notifications ADD COLUMN IF NOT EXISTS progress INTEGER NOT NULL DEFAULT 100;")
        cursor.execute("ALTER TABLE user_notifications ADD COLUMN IF NOT EXISTS duration_ms DOUBLE PRECISION;")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_user_notifications_user ON user_notifications(user_id, id DESC);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_user_notifications_unread ON user_notifications(user_id, is_read);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_user_notifications_task_key ON user_notifications(task_key);")

        # DB Dumps Table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS db_dumps (
                id BIGSERIAL PRIMARY KEY,
                project_id BIGINT REFERENCES projects(id) ON DELETE SET NULL,
                user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                dump_name VARCHAR(200) NOT NULL,
                dump_version VARCHAR(50) NOT NULL DEFAULT 'v1.0.0',
                dump_type VARCHAR(50) NOT NULL DEFAULT 'schema_only',
                engine VARCHAR(50) NOT NULL,
                database_name VARCHAR(200) NOT NULL,
                host VARCHAR(255) NOT NULL,
                file_path TEXT NOT NULL,
                file_size_kb DOUBLE PRECISION,
                tables_included INTEGER,
                rows_included INTEGER,
                status VARCHAR(30) NOT NULL DEFAULT 'pending',
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            );
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_db_dumps_user_id ON db_dumps(user_id);")

        # Comparison Reports History Table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS comparison_reports (
                id BIGSERIAL PRIMARY KEY,
                project_id BIGINT REFERENCES projects(id) ON DELETE SET NULL,
                user_id BIGINT REFERENCES users(id) ON DELETE CASCADE,
                scan_type VARCHAR(50) NOT NULL,
                status VARCHAR(50) NOT NULL,
                summary_metrics TEXT NOT NULL,
                report_data TEXT NOT NULL,
                file_path_html TEXT,
                file_path_excel TEXT,
                file_path_pdf TEXT,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            );
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_reports_project_id ON comparison_reports(project_id);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_reports_user_id ON comparison_reports(user_id);")

        # Migration Execution History Table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS migration_history (
                id BIGSERIAL PRIMARY KEY,
                report_id BIGINT REFERENCES comparison_reports(id) ON DELETE SET NULL,
                project_id BIGINT REFERENCES projects(id) ON DELETE SET NULL,
                project_name VARCHAR(200),
                target_engine VARCHAR(50) NOT NULL,
                target_database VARCHAR(200) NOT NULL,
                total_statements INTEGER NOT NULL DEFAULT 0,
                executed_count INTEGER NOT NULL DEFAULT 0,
                failed_count INTEGER NOT NULL DEFAULT 0,
                dry_run BOOLEAN NOT NULL DEFAULT FALSE,
                statements_json TEXT NOT NULL,
                execution_log TEXT NOT NULL,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            );
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_migration_history_project_id ON migration_history(project_id);")

        # Seed Default Admin User if not exists
        cursor.execute(
            "SELECT id FROM users WHERE username = %s OR email = %s",
            (DEFAULT_ADMIN_USER, DEFAULT_ADMIN_EMAIL),
        )
        admin = cursor.fetchone()
        if not admin:
            salt = bcrypt.gensalt()
            hashed = bcrypt.hashpw(DEFAULT_ADMIN_PASSWORD.encode("utf-8")[:72], salt).decode("utf-8")
            cursor.execute(
                """
                INSERT INTO users (username, email, hashed_password, role)
                VALUES (%s, %s, %s, 'admin')
                RETURNING id
                """,
                (DEFAULT_ADMIN_USER, DEFAULT_ADMIN_EMAIL, hashed),
            )
            admin_id = cursor.fetchone()["id"]
            logger.info("Initialized default admin user: %s (ID: %s)", DEFAULT_ADMIN_USER, admin_id)
        else:
            cursor.execute("UPDATE users SET role = 'admin' WHERE id = %s", (admin["id"],))

        # Seed initial migration history only when explicitly enabled
        if SEED_SAMPLE_DATA:
            cursor.execute("SELECT COUNT(*) AS cnt FROM migration_history")
            if cursor.fetchone()["cnt"] == 0:
                sample_stmts_1 = [
                    'ALTER TABLE "CUSTOMERS" ADD ("PHONE_NUMBER" VARCHAR2(30));',
                    'CREATE INDEX "IDX_CUST_EMAIL" ON "CUSTOMERS" ("EMAIL");',
                    'ALTER TABLE "ORDERS" ADD CONSTRAINT "FK_ORDERS_CUST" FOREIGN KEY ("CUSTOMER_ID") REFERENCES "CUSTOMERS"("ID");',
                    'INSERT INTO "LOOKUP_STATUS" ("STATUS_CODE", "STATUS_DESC") VALUES (\'ACTIVE\', \'Active Customer Account\');',
                ]
                sample_log_1 = [
                    {"success": True, "statement": sample_stmts_1[0], "message": "Statement executed successfully in 4.2ms", "latency_ms": 4.2},
                    {"success": True, "statement": sample_stmts_1[1], "message": "Statement executed successfully in 12.1ms", "latency_ms": 12.1},
                    {"success": True, "statement": sample_stmts_1[2], "message": "Statement executed successfully in 18.5ms", "latency_ms": 18.5},
                    {"success": True, "statement": sample_stmts_1[3], "message": "Statement executed successfully in 3.1ms", "latency_ms": 3.1},
                ]
                cursor.execute(
                    """
                    INSERT INTO migration_history
                    (report_id, project_id, project_name, target_engine, target_database,
                     total_statements, executed_count, failed_count, dry_run, statements_json, execution_log, created_at)
                    VALUES (NULL, NULL, 'Master Data Test', 'ORACLE', 'FREEPDB1', 4, 4, 0, FALSE, %s, %s, NOW() - INTERVAL '2 hours')
                    """,
                    (json.dumps(sample_stmts_1), json.dumps(sample_log_1)),
                )

                sample_stmts_2 = [
                    "ALTER TABLE customers ADD COLUMN IF NOT EXISTS loyalty_tier VARCHAR(50);",
                    "CREATE INDEX IF NOT EXISTS idx_orders_placed_at ON orders (order_date);",
                    "ALTER TABLE orders ADD CONSTRAINT fk_orders_customer FOREIGN KEY (customer_id) REFERENCES customers(id);",
                ]
                sample_log_2 = [
                    {"success": True, "statement": sample_stmts_2[0], "message": "[DRY RUN] Statement validated successfully against PostgreSQL catalog", "latency_ms": 1.1},
                    {"success": True, "statement": sample_stmts_2[1], "message": "[DRY RUN] Statement validated successfully against PostgreSQL catalog", "latency_ms": 1.4},
                    {"success": True, "statement": sample_stmts_2[2], "message": "[DRY RUN] Statement validated successfully against PostgreSQL catalog", "latency_ms": 1.9},
                ]
                cursor.execute(
                    """
                    INSERT INTO migration_history
                    (report_id, project_id, project_name, target_engine, target_database,
                     total_statements, executed_count, failed_count, dry_run, statements_json, execution_log, created_at)
                    VALUES (NULL, NULL, 'Master Data Test', 'POSTGRESQL', 'dblens_pg_target', 3, 3, 0, TRUE, %s, %s, NOW() - INTERVAL '1 day')
                    """,
                    (json.dumps(sample_stmts_2), json.dumps(sample_log_2)),
                )
                logger.info("Initialized default migration history seed records.")


def ensure_user_starter_data(user_id: int):
    """No-op: Users create real projects and trigger comparisons dynamically via the UI or API."""
    return
