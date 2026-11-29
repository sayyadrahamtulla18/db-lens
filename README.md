# DB-Lens Suite

> **Open-Source Cross-Database Schema Introspection, Compatibility Analysis, Row-Level Data Diffing, SQL Dump & Safe Migration Platform.**

[![Angular](https://img.shields.io/badge/Frontend-Angular%2018-dd0031?logo=angular)](frontend/)
[![Spring Boot](https://img.shields.io/badge/Core%20API-Spring%20Boot%204.2%20%7C%20Java%2021-6db33f?logo=springboot)](services/spring-core-backend/)
[![FastAPI](https://img.shields.io/badge/Analytics%20Engine-FastAPI%20%7C%20Python%203.12-009688?logo=fastapi)](services/python-engine/)
[![PostgreSQL](https://img.shields.io/badge/Database-PostgreSQL%2016%20%2B%20Flyway-4169e1?logo=postgresql)](services/spring-core-backend/src/main/resources/db/migration/V1__init.sql)
[![Redis](https://img.shields.io/badge/Cache%20%26%20Queue-Redis%207-dc382d?logo=redis)](docker-compose.yml)
[![Docker](https://img.shields.io/badge/Orchestration-Docker%20Compose-2496ed?logo=docker)](docker-compose.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

DB-Lens helps **DBAs, Backend Engineers, and DevOps Teams** compare heterogeneous or homogeneous databases (**MySQL, PostgreSQL, Oracle, and SQL Server**), detect schema and row-level data drift, generate dialect-aware DDL/DML migration scripts with safety guards, and export audit-ready **HTML, PDF, and Excel** reports.

---

## Table of Contents

- [System Architecture](#system-architecture)
- [End-to-End Request & Async Flow](#end-to-end-request--async-flow)
- [Technology Stack](#technology-stack)
- [Features & Screenshots](#features--screenshots)
- [Repository Structure](#repository-structure)
- [Quickstart (Docker Compose)](#quickstart-docker-compose)
- [Local Development & Testing](#local-development--testing)
- [Contributing & License](#contributing--license)

---

## System Architecture

DB-Lens uses a **5-tier polyglot microservices architecture** fronted by NGINX, with a single shared **PostgreSQL 16** system of record (governed by **Flyway**) and **Redis 7** for distributed JWT revocation, rate limiting, and async job state.

```mermaid
flowchart TB
    User([Engineer / DBA Browser]) -->|"HTTP :80"| GW["Tier 2: NGINX API Gateway<br/>(CORS Allowlist, VAPT Headers, Rate Limits)"]

    GW -->|"Static SPA /"| FE["Tier 1: Angular 18 Frontend<br/>(Lazy-Loaded Standalone UI)"]
    GW -->|"/api/auth/*, /api/admin/*, /api/database/*"| SB["Tier 3: Spring Boot Core (:8080)<br/>(Auth, RBAC, Admin Stats, JDBC Preflight)"]
    GW -->|"/api/projects/*, /api/comparisons/*, /api/migrations/*<br/>/api/dumps/*, /api/jobs/*, /api/reports/*"| PY["Tier 4: Python FastAPI Engine (:8000)<br/>(3-Scope Diffing, Type Mapping, DDL/Dump, Exports)"]

    SB -->|"JPA + Flyway + JdbcTemplate"| PG[("Tier 5: PostgreSQL 16 (dblens)<br/>Unified System of Record")]
    PY -->|"psycopg2 ThreadedConnectionPool"| PG

    SB <-->|"JWT Blacklist & Login Rate Limit"| RD[("Tier 5: Redis 7<br/>Shared Cache & Job State")]
    PY <-->|"JWT Blacklist, API Rate Limit & Async Jobs"| RD

    PY -.->|"Introspect & Migrate"| EXT[("External Source & Target DBs<br/>MySQL · PostgreSQL · Oracle · MSSQL · Demo")]
```

---

## End-to-End Request & Async Flow

```mermaid
sequenceDiagram
    autonumber
    participant UI as Angular 18 SPA
    participant GW as NGINX Gateway
    participant SB as Spring Boot Core
    participant RD as Redis 7
    participant PY as Python FastAPI Engine
    participant PG as PostgreSQL 16

    UI->>GW: POST /api/auth/login
    GW->>SB: Forward (rate-limited 10 req/min)
    SB->>PG: Verify BCrypt user credentials
    SB-->>UI: Return HS256 JWT (sub, username, role, jti)

    UI->>GW: POST /api/jobs/comparisons (Bearer JWT)
    GW->>PY: Forward (rate-limited 120 req/min)
    PY->>RD: Verify JWT not in auth:jwt_blacklist:<jti>
    PY-->>UI: 202 Accepted { job_id }
    PY->>PY: Run 3-Scope DatabaseComparator in worker pool
    PY->>PG: Persist report in comparison_reports
    PY->>RD: Update job progress (100% COMPLETED)

    UI->>GW: GET /api/jobs/{job_id}
    GW->>PY: Poll job state
    PY-->>UI: Full schema_diffs, data_diffs & report_id
```

---

## Technology Stack

| Layer | Technologies | Purpose |
|---|---|---|
| **Presentation** | **Angular 18**, TypeScript 5.5, Signals, Karma + Jasmine | Lazy-loaded standalone UI, input sanitization, reactive diff explorer |
| **API Gateway** | **NGINX** | Reverse proxy, VAPT security headers, CORS allowlist, `auth_limit` (`10r/m`) & `api_limit` (`120r/m`) |
| **Core & Identity** | **Java 21**, **Spring Boot 4.2**, Spring Security, **Flyway**, JDBC | JWT (`HS256`) issuance, RBAC, Admin console, JDBC preflight, schema migrations |
| **Analytics Engine** | **Python 3.12**, **FastAPI**, Pydantic, `psycopg2`, `pymysql`, `oracledb`, `pymssql` | Cross-DB introspection, type compatibility mapping, DDL generation, SQL dumps |
| **Reporting** | **ReportLab**, **openpyxl**, HTML5 templates | Audit-ready PDF, Excel (`.xlsx`), and styled HTML report downloads |
| **Data & Cache** | **PostgreSQL 16**, **Redis 7** | Single relational store (`V1__init.sql`), JWT blacklist, rate limiting, job state |
| **Containers** | **Docker & Docker Compose** | Reproducible 6-container local and server deployment with healthchecks |

---

## Features & Screenshots

> **Screenshot Directory:** Place captured UI screenshots inside [`docs/screenshots/`](docs/screenshots/) using the filenames below so they render automatically on GitHub.

### 1. Authentication & Role-Based Access Control (RBAC)
Spring Boot issues `HS256` JWTs backed by BCrypt password hashing, Redis brute-force login throttling, and instant token revocation on logout (`/api/auth/logout`). Both Spring Boot and Python validate the same token and Redis blacklist.

![Login & RBAC](docs/screenshots/01-login-auth.png)

### 2. Workspace Dashboard & Paginated Scan History
Displays all saved source/target database pairs, drift status badges, quick re-scan triggers (`schema`, `master_data`, `full`), per-project scan history modals, and server-side paginated/searchable comparison reports.

![Workspace Dashboard](docs/screenshots/02-dashboard.png)

### 3. Guided Connection Wizard & Dual Pre-Flight Tester
Step-by-step setup for **MySQL, PostgreSQL, Oracle, and SQL Server** (plus built-in **Demo Mode** for instant evaluation). Runs concurrent source + target reachability checks and reports connection latency (`ms`) before saving.

![Setup Wizard & Pre-Flight](docs/screenshots/03-wizard-preflight.png)

### 4. 3-Scope Visual Diff Explorer & Multi-Format Exports
Inspects differences across three scopes—**Schema Only**, **Schema + Master Data**, and **Schema + Full Data**—with cascading filters for missing/extra tables, column type compatibility (`AUTO_CONVERTIBLE`, `NARROWING_RISK`, `UNSUPPORTED`), and row mismatches, plus one-click **HTML / PDF / Excel** exports.

![Comparison Diff Explorer](docs/screenshots/04-comparison-diff.png)

### 5. Risk-Tiered Migration Generator & Safe Execution Console
Generates dialect-specific DDL/DML classified into `safe`, `standard`, and `destructive` tiers. Enforces **Dry-Run simulation** and a **Target Database Name Confirmation Guard** before executing live statements, recording every run in `migration_history`.

![Migration Execution Console](docs/screenshots/05-migration-execution.png)

### 6. Cross-Engine SQL Dump Manager
Generates downloadable `.sql` snapshots (schema-only, master-data, or complete data) asynchronously for MySQL, PostgreSQL, Oracle, and SQL Server with file size, table count, and row count tracking.

![SQL Dump Manager](docs/screenshots/06-dump-manager.png)

### 7. Admin Console & Live Platform Metrics
Admin-only portal (`/admin`) to create users, promote/demote roles (with last-admin protection), delete accounts (revoking active JWTs in Redis), and monitor live PostgreSQL `total_users`, `total_projects`, and `total_scans` metrics.

![Admin Console](docs/screenshots/07-admin-console.png)

---

## Repository Structure

```text
db-lens/
├── docker-compose.yml                  # 6-service orchestration (Gateway, FE, Spring, Python, Postgres, Redis)
├── README.md
├── docs/screenshots/                   # Feature screenshots for documentation
│
├── gateway/                            # Tier 2: NGINX API Gateway
│   ├── Dockerfile
│   └── nginx.conf
│
├── frontend/                           # Tier 1: Angular 18 Standalone SPA
│   ├── angular.json
│   ├── package.json
│   └── src/app/
│       ├── app.routes.ts               # Lazy-loaded feature routes
│       ├── core/                       # config/, directives/, guards/, interceptors/, models/, security/, services/
│       ├── features/                   # admin/, auth/, comparison/, dashboard/, dumps/, execution/, wizard/
│       └── shared/components/          # connection-tester, diff-card, export-dropdown, modal, navbar, sidebar, status-badge
│
└── services/
    ├── spring-core-backend/            # Tier 3: Spring Boot 4.2 / Java 21
    │   ├── pom.xml
    │   └── src/main/
    │       ├── java/.../auth/          # JWT, RBAC, Redis blacklist, AdminUserService
    │       └── resources/db/migration/
    │           └── V1__init.sql        # Flyway unified schema (users, projects, db_dumps, comparison_reports, migration_history)
    │
    └── python-engine/                  # Tier 4: FastAPI / Python 3.12
        ├── requirements.txt
        ├── .env.example
        ├── app/
        │   ├── main.py                 # FastAPI app, lifespan, middleware
        │   ├── auth.py                 # Shared HS256 JWT + Redis blacklist validation
        │   ├── database.py             # psycopg2 ThreadedConnectionPool -> PostgreSQL
        │   ├── redis_client.py         # Shared Redis client singleton
        │   ├── adapters/               # base, factory, mysql, postgres, oracle, mssql, demo
        │   ├── engine/                 # comparator, type_mapping, migration_generator, sql_sanitizer, dump_engine
        │   ├── exporters/              # html_exporter, excel_exporter, pdf_exporter
        │   ├── jobs/                   # AsyncJobDispatcher & Redis-backed JobStateStore
        │   ├── middleware/             # Lua-atomic ApiRateLimitMiddleware
        │   └── routes/                 # connections, projects, comparisons, migrations, dumps, jobs, reports
        └── tests/test_suite.py
```

---

## Quickstart (Docker Compose)

```bash
# 1. Configure environment variables (optional: customize DBLENS_JWT_SECRET / DB credentials)
cp .env.example .env

# 2. Start the full 6-container stack
docker compose up --build -d

# 3. Verify all containers are healthy
docker compose ps
```

### Exposed Services & Ports

| Service | Container | Host Access | Purpose |
|---|---|---|---|
| **NGINX Gateway** | `dblens-gateway` | `http://localhost:80` | Unified web UI & API entrypoint |
| **Spring Boot Core** | `dblens-spring-backend` | `127.0.0.1:8080` | Auth, RBAC, Admin & JDBC preflight (loopback-only) |
| **Python Engine** | `dblens-python-engine` | `127.0.0.1:8000` | Comparison, migration, dump & export API (loopback-only) |
| **PostgreSQL 16** | `dblens-postgres` | `127.0.0.1:5433` | Unified relational datastore (loopback-only) |
| **Redis 7** | `dblens-redis` | `127.0.0.1:6379` | JWT blacklist, rate limiting & async job state (loopback-only) |

---

## Local Development & Testing

### 1. Spring Boot Core (`services/spring-core-backend/`)
```bash
cd services/spring-core-backend
./mvnw test
./mvnw spring-boot:run
```

### 2. Python Analytics Engine (`services/python-engine/`)
```bash
cd services/python-engine
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
PYTHONPATH=. pytest -v tests/test_suite.py
uvicorn app.main:app --port 8000 --reload
```

### 3. Angular Frontend (`frontend/`)
```bash
cd frontend
npm install
npx ng test --watch=false --browsers=ChromeHeadless
npx ng build --configuration production
npm start   # http://localhost:4200
```

---

## Contributing & License

Contributions are welcome! Please open an issue to discuss major architectural changes, ensure all relevant test suites pass (`./mvnw test`, `pytest`, and `ng test`) before submitting a pull request, and avoid committing local `.env` files or database credentials.

Licensed under the [MIT License](LICENSE).
