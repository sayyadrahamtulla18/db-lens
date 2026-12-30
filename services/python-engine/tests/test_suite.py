import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.database import init_db, is_postgres_available
from app.engine.type_mapping import assess_compatibility, normalize_type

client = TestClient(app)

_PG_AVAILABLE = is_postgres_available()
requires_postgres = pytest.mark.skipif(
    not _PG_AVAILABLE,
    reason="PostgreSQL is not reachable on DATABASE_URL",
)


@pytest.fixture(scope="session", autouse=True)
def setup_database():
    if _PG_AVAILABLE:
        init_db()


# ---------------- Module A: Cross-Service JWT & Auth Guard Tests ----------------

@requires_postgres
def test_spring_boot_jwt_authorizes_protected_projects():
    from app.auth import create_access_token

    token = create_access_token({
        "sub": "1",
        "username": "admin",
        "role": "admin",
        "jti": "test-admin-jti",
    })
    res = client.get("/api/projects", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    assert isinstance(res.json(), list)


def test_python_accepts_spring_boot_jwt_claims_without_sqlite_user():
    from fastapi import Depends
    from app.auth import create_access_token, get_current_user

    spring_like_token = create_access_token({
        "sub": "9999",
        "username": "spring_engineer",
        "role": "engineer",
        "jti": "test-jti-123",
    })
    # Verify get_current_user extracts claims directly without SQLite lookup
    from fastapi.security import HTTPAuthorizationCredentials

    user = get_current_user(HTTPAuthorizationCredentials(scheme="Bearer", credentials=spring_like_token))
    assert user["id"] == 9999
    assert user["username"] == "spring_engineer"
    assert user["role"] == "engineer"


# ---------------- Module B: Pre-Flight Tests ----------------

def test_preflight_dual_ping():
    payload = {
        "source": {
            "engine": "mysql",
            "host": "192.168.12.94",
            "port": 3306,
            "database": "NETRAA",
            "username": "root",
            "password": "pwd"
        },
        "target": {
            "engine": "oracle",
            "host": "192.168.0.68",
            "port": 1521,
            "database": "XEPDB1",
            "username": "NETRAA",
            "password": "pwd"
        }
    }
    response = client.post("/api/projects/test-dual-connection", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["both_connected"] is True
    assert data["source"]["success"] is True
    assert data["target"]["success"] is True
    assert data["source"]["latency_ms"] is not None
    assert data["target"]["latency_ms"] is not None


# ---------------- Module C: Comparison Scopes & Engine Tests ----------------

@requires_postgres
def test_scope_1_schema_only():
    payload = {
        "name": "Schema Scope Test",
        "scan_type": "schema",
        "source_config": {
            "engine": "mysql",
            "host": "192.168.12.94",
            "port": 3306,
            "database": "NETRAA",
            "username": "root"
        },
        "target_config": {
            "engine": "oracle",
            "host": "192.168.0.68",
            "port": 1521,
            "database": "XEPDB1",
            "username": "NETRAA"
        }
    }
    response = client.post("/api/comparisons/run", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["scan_type"] == "schema"
    assert "schema_diffs" in data
    assert data["metrics"]["schema_diff_count"] > 0
    # In schema-only mode, data diff count should be 0
    assert data["metrics"]["data_mismatch_count"] == 0


@requires_postgres
def test_scope_2_master_data_selective():
    payload = {
        "name": "Master Data Test",
        "scan_type": "master_data",
        "selected_tables": ["FEATURE_MASTER", "USER_TYPE_CRUD_MAPPING"],
        "source_config": {
            "engine": "mysql",
            "host": "192.168.12.94",
            "port": 3306,
            "database": "NETRAA",
            "username": "root"
        },
        "target_config": {
            "engine": "oracle",
            "host": "192.168.0.68",
            "port": 1521,
            "database": "XEPDB1",
            "username": "NETRAA"
        }
    }
    response = client.post("/api/comparisons/run", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["scan_type"] == "master_data"
    assert data["metrics"]["data_mismatch_count"] > 0


@requires_postgres
def test_scope_3_full_scan():
    payload = {
        "name": "Full Scan Test",
        "scan_type": "full",
        "source_config": {
            "engine": "mysql",
            "host": "192.168.12.94",
            "port": 3306,
            "database": "NETRAA",
            "username": "root"
        },
        "target_config": {
            "engine": "oracle",
            "host": "192.168.0.68",
            "port": 1521,
            "database": "XEPDB1",
            "username": "NETRAA"
        }
    }
    response = client.post("/api/comparisons/run", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["scan_type"] == "full"
    assert data["metrics"]["schema_diff_count"] > 0
    assert data["metrics"]["data_mismatch_count"] > 0


def test_canonical_type_mapping():
    assert normalize_type("VARCHAR2(255)") == "STRING"
    assert normalize_type("BIGINT(20)") == "BIGINT"
    assert normalize_type("NUMBER(10)") == "INT"
    assert normalize_type("NUMBER(10, 2)") == "DECIMAL"

    compat, _ = assess_compatibility("VARCHAR", "VARCHAR2", "mysql", "oracle", 100, 100)
    assert compat == "compatible"

    compat_json, _ = assess_compatibility("JSON", "CLOB", "mysql", "oracle")
    assert compat_json == "conversion"


# ---------------- Module D: Targeted Migration Execution Tests ----------------

@requires_postgres
def test_migration_generation_and_safety_guard():
    # 1. Fetch latest report id
    rep_res = client.get("/api/reports")
    assert rep_res.status_code == 200
    reports = rep_res.json()
    assert len(reports) > 0
    report_id = reports[0]["id"]

    # 1. Generate plan for latest report
    gen_res = client.post("/api/migration/generate", json={"report_id": report_id, "safety_mode": "safe"})
    assert gen_res.status_code == 200
    statements = gen_res.json()["statements"]
    assert len(statements) > 0

    # 2. Safety confirmation guard must reject if typed target db name doesn't match
    exec_bad = client.post("/api/migration/execute", json={
        "report_id": report_id,
        "statements": [statements[0]["sql"]],
        "target_db_confirmation": "WRONG_DB_NAME",
        "dry_run": False
    })
    assert exec_bad.status_code == 400

    # 3. Dry-run execution succeeds
    exec_dry = client.post("/api/migration/execute", json={
        "report_id": report_id,
        "statements": [statements[0]["sql"]],
        "target_db_confirmation": "XEPDB1",
        "dry_run": True
    })
    assert exec_dry.status_code == 200
    assert exec_dry.json()["dry_run"] is True


# ---------------- Module E: Multi-Format Reports & History Tests ----------------

@requires_postgres
def test_multi_format_exports():
    rep_res = client.get("/api/reports")
    assert rep_res.status_code == 200
    reports = rep_res.json()
    assert len(reports) > 0
    report_id = reports[0]["id"]

    # HTML Export
    html_res = client.get(f"/api/reports/{report_id}/export/html")
    assert html_res.status_code == 200
    assert "text/html" in html_res.headers["content-type"]
    assert "<!DOCTYPE html>" in html_res.text

    # Excel Export
    excel_res = client.get(f"/api/reports/{report_id}/export/excel")
    assert excel_res.status_code == 200
    assert "spreadsheetml.sheet" in excel_res.headers["content-type"]
    assert len(excel_res.content) > 1000

    # PDF Export
    pdf_res = client.get(f"/api/reports/{report_id}/export/pdf")
    assert pdf_res.status_code == 200
    assert "application/pdf" in pdf_res.headers["content-type"]
    assert pdf_res.content.startswith(b"%PDF")


@requires_postgres
def test_reports_history_list():
    response = client.get("/api/reports")
    assert response.status_code == 200
    reports = response.json()
    assert isinstance(reports, list)
    assert len(reports) >= 1
    first = reports[0]
    assert "id" in first
    assert "scan_type" in first
    assert "metrics" in first


@requires_postgres
def test_reports_pagination():
    # Page 1 with page_size=2
    response = client.get("/api/reports?page=1&page_size=2")
    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert "total" in data
    assert "page" in data
    assert "page_size" in data
    assert "total_pages" in data
    assert "has_next" in data
    assert "has_prev" in data
    assert len(data["items"]) == 2
    assert data["page"] == 1
    assert data["has_prev"] is False

    # Page 2
    res2 = client.get("/api/reports?page=2&page_size=2")
    assert res2.status_code == 200
    data2 = res2.json()
    assert len(data2["items"]) >= 1
    assert data2["page"] == 2
    assert data2["has_prev"] is True

    # Search filter
    res_search = client.get("/api/reports?page=1&page_size=5&search=Schema")
    assert res_search.status_code == 200
    assert res_search.json()["total"] >= 1


# ---------------- Module F: Async Job Queue & Live Progress Tracking ----------------

@requires_postgres
def test_async_comparison_job_enqueue_and_poll():
    import time

    payload = {
        "name": "Async Test Scan",
        "scan_type": "schema",
        "source_config": {
            "engine": "mysql",
            "host": "192.168.12.94",
            "port": 3306,
            "database": "NETRAA",
            "username": "root",
        },
        "target_config": {
            "engine": "oracle",
            "host": "192.168.0.68",
            "port": 1521,
            "database": "XEPDB1",
            "username": "NETRAA",
        },
    }
    res = client.post("/api/jobs/comparisons", json=payload)
    assert res.status_code == 202
    job = res.json()
    job_id = job["job_id"]
    assert job["status"] in ("PENDING", "RUNNING", "COMPLETED")

    final_job = job
    for _ in range(50):
        poll = client.get(f"/api/jobs/{job_id}")
        assert poll.status_code == 200
        final_job = poll.json()
        if final_job["status"] in ("COMPLETED", "FAILED"):
            break
        time.sleep(0.1)

    assert final_job["status"] == "COMPLETED"
    assert final_job["progress"] == 100
    assert final_job["result"] is not None
    assert final_job["result"]["scan_type"] == "schema"
    assert "schema_diffs" in final_job["result"]

    missing = client.get("/api/jobs/non-existent-job-id")
    assert missing.status_code == 404


def test_api_rate_limit_headers_and_429(monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from app.middleware.rate_limit import ApiRateLimitMiddleware

    # 1. Verify main app exposes rate-limit headers on a non-health endpoint
    res = client.post(
        "/api/projects/test-dual-connection",
        json={
            "source": {"engine": "mysql", "host": "192.168.12.94", "port": 3306, "database": "NETRAA", "username": "root"},
            "target": {"engine": "oracle", "host": "192.168.0.68", "port": 1521, "database": "XEPDB1", "username": "NETRAA"},
        },
    )
    assert res.status_code == 200
    assert "X-RateLimit-Limit" in res.headers
    assert "X-RateLimit-Remaining" in res.headers

    # 2. Verify 429 enforcement when threshold is exceeded (isolated from shared Redis state)
    monkeypatch.setenv("REDIS_URL", "redis://127.0.0.1:0/0")
    monkeypatch.setattr("app.redis_client.get_redis_client", lambda: None)
    limited_app = FastAPI()
    limited_app.add_middleware(ApiRateLimitMiddleware, max_requests=2, window_seconds=60)

    @limited_app.get("/api/ping")
    def ping():
        return {"ok": True}

    limited_client = TestClient(limited_app)
    headers = {"X-Forwarded-For": "198.51.100.77"}
    assert limited_client.get("/api/ping", headers=headers).status_code == 200
    assert limited_client.get("/api/ping", headers=headers).status_code == 200
    blocked = limited_client.get("/api/ping", headers=headers)
    assert blocked.status_code == 429
    assert "Retry-After" in blocked.headers


def test_rate_limit_ignores_forwarded_for_from_untrusted_peer(monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from app.middleware.rate_limit import ApiRateLimitMiddleware

    monkeypatch.setenv("REDIS_URL", "redis://127.0.0.1:0/0")
    monkeypatch.setattr("app.redis_client.get_redis_client", lambda: None)
    limited_app = FastAPI()
    limited_app.add_middleware(ApiRateLimitMiddleware, max_requests=2, window_seconds=60)

    @limited_app.get("/api/ping")
    def ping():
        return {"ok": True}

    # The direct peer is not a trusted proxy, so rotating X-Forwarded-For must not
    # create a fresh bucket for every request.
    client = TestClient(limited_app, client=("203.0.113.9", 50000))
    assert client.get("/api/ping", headers={"X-Forwarded-For": "198.51.100.20"}).status_code == 200
    assert client.get("/api/ping", headers={"X-Forwarded-For": "198.51.100.21"}).status_code == 200
    assert client.get("/api/ping", headers={"X-Forwarded-For": "198.51.100.22"}).status_code == 429


def test_rate_limit_honours_forwarded_for_from_trusted_proxy(monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from app.middleware.rate_limit import ApiRateLimitMiddleware

    monkeypatch.setenv("REDIS_URL", "redis://127.0.0.1:0/0")
    monkeypatch.setattr("app.redis_client.get_redis_client", lambda: None)
    limited_app = FastAPI()
    limited_app.add_middleware(ApiRateLimitMiddleware, max_requests=2, window_seconds=60)

    @limited_app.get("/api/ping")
    def ping():
        return {"ok": True}

    # Loopback is trusted by default, so each distinct forwarded client gets its own bucket.
    client = TestClient(limited_app, client=("127.0.0.1", 50000))
    for i in range(3):
        response = client.get("/api/ping", headers={"X-Forwarded-For": f"198.51.100.{i}"})
        assert response.status_code == 200


def test_import_sql_dump_dry_run_and_live(monkeypatch):
    import json
    from app.engine.dump_engine import import_sql_dump

    sample_sql = """
    -- Header comment
    CREATE TABLE users (id INT PRIMARY KEY, name VARCHAR(100));
    INSERT INTO users (id, name) VALUES (1, 'Alice');
    """
    cfg = {"engine": "postgresql", "host": "localhost", "port": 5432, "database": "target_db", "username": "postgres"}

    # 1. Dry-run should parse statements without executing
    dry_res = import_sql_dump(sample_sql, cfg, dry_run=True)
    assert dry_res["success"] is True
    assert dry_res["dry_run"] is True
    assert dry_res["total_statements"] == 2
    assert dry_res["executed_count"] == 0
    assert len(dry_res["execution_log"]) == 2

    # 2. Live execution via mocked adapter
    executed = []

    class DummyAdapter:
        def execute_statement(self, sql, dry_run=True):
            executed.append(sql)
            return {"success": True, "dry_run": False, "rows_affected": 1, "duration_ms": 2.5, "sql": sql}

    monkeypatch.setattr("app.engine.dump_engine.get_adapter", lambda *args, **kwargs: DummyAdapter())
    live_res = import_sql_dump(sample_sql, cfg, dry_run=False)
    assert live_res["success"] is True
    assert live_res["executed_count"] == 2
    assert live_res["failed_count"] == 0
    assert live_res["rows_affected"] == 2
    assert len(executed) == 2

    # 3. API route safety guard & dry-run upload (mock auth dependency so no live Postgres needed)
    from app.main import app as fastapi_app
    from app.auth import get_optional_current_user

    fastapi_app.dependency_overrides[get_optional_current_user] = lambda: {"id": 1, "username": "test"}
    try:
        bad_confirm = client.post(
            "/api/dumps/import",
            data={
                "target_config": json.dumps(cfg),
                "sql_content": sample_sql,
                "dry_run": "false",
                "stop_on_error": "true",
                "target_db_confirmation": "wrong_db",
            },
        )
        assert bad_confirm.status_code == 400
        assert "Safety verification failed" in bad_confirm.json()["detail"]

        # 4. API route succeeds on dry_run with uploaded .sql file
        ok_upload = client.post(
            "/api/dumps/import",
            data={
                "target_config": json.dumps(cfg),
                "dry_run": "true",
                "stop_on_error": "true",
            },
            files={"file": ("backup.sql", sample_sql.encode("utf-8"), "application/sql")},
        )
        assert ok_upload.status_code == 200
        body = ok_upload.json()
        assert body["success"] is True
        assert body["total_statements"] == 2
    finally:
        fastapi_app.dependency_overrides.pop(get_optional_current_user, None)
