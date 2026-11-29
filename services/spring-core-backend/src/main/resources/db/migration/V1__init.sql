-- ==============================================================================
-- DB-Lens Unified PostgreSQL Schema (Spring Boot Core + Python Analytics Engine)
-- ==============================================================================

CREATE TABLE IF NOT EXISTS users (
    id BIGSERIAL PRIMARY KEY,
    username VARCHAR(50) UNIQUE NOT NULL,
    email VARCHAR(255) UNIQUE NOT NULL,
    hashed_password VARCHAR(255) NOT NULL,
    role VARCHAR(30) NOT NULL DEFAULT 'user',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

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
CREATE INDEX IF NOT EXISTS idx_projects_user_id ON projects(user_id);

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
CREATE INDEX IF NOT EXISTS idx_db_dumps_user_id ON db_dumps(user_id);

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
CREATE INDEX IF NOT EXISTS idx_reports_project_id ON comparison_reports(project_id);
CREATE INDEX IF NOT EXISTS idx_reports_user_id ON comparison_reports(user_id);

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
CREATE INDEX IF NOT EXISTS idx_migration_history_project_id ON migration_history(project_id);
