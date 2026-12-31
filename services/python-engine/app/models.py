from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field, ConfigDict


# ==================== Auth Models ====================

class UserRegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=6)


class UserLoginRequest(BaseModel):
    username_or_email: Optional[str] = None
    username: Optional[str] = None
    email: Optional[str] = None
    password: str

    def get_identifier(self) -> str:
        return (self.username_or_email or self.username or self.email or "").strip()


class UserResponse(BaseModel):
    id: int
    username: str
    email: str
    role: str = "user"
    created_at: Optional[str] = None
    project_count: Optional[int] = 0
    scan_count: Optional[int] = 0


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class UserCreateAdminRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=6)
    role: str = Field(default="user", description="admin, engineer, analyst, auditor")


class UserRoleUpdateRequest(BaseModel):
    role: str = Field(..., description="admin, engineer, analyst, auditor")


class AdminStatsResponse(BaseModel):
    total_users: int
    admin_count: int
    total_projects: int
    total_scans: int
    active_connections: int = 8
    system_status: str = "healthy"


# ==================== Database Connection Models ====================

class DatabaseConfig(BaseModel):
    engine: str = Field(..., description="mysql, postgresql, oracle, sqlserver")
    host: str = "localhost"
    port: int = 3306
    database: str = "NETRAA"
    username: str = "root"
    password: str = ""
    schema_name: Optional[str] = Field(default=None, alias="schema")
    version: Optional[str] = "8.0"
    env: Optional[str] = "UAT"

    model_config = ConfigDict(populate_by_name=True)


class ConnectionTestResult(BaseModel):
    success: bool
    latency_ms: Optional[float] = None
    version: Optional[str] = None
    server_time: Optional[str] = None
    tables_count: Optional[int] = None
    message: str
    error: Optional[str] = None


class DualConnectionTestResult(BaseModel):
    source: ConnectionTestResult
    target: ConnectionTestResult
    both_connected: bool


# ==================== Project Models ====================

class DBPair(BaseModel):
    """A named source → target database pair within a project."""
    pair_name: str = Field(default="Default Pair", description="Label for this DB pair, e.g. 'Production vs UAT'")
    source_config: DatabaseConfig
    target_config: DatabaseConfig


class ProjectMemberInviteInput(BaseModel):
    user_id: Optional[int] = None
    username_or_email: Optional[str] = None
    project_role: str = Field(default="viewer")
    permissions: Optional[List[str]] = None


class ProjectCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=150)
    description: Optional[str] = Field(default=None, max_length=500)
    client: Optional[str] = Field(default=None, max_length=200, description="Client / organisation name")
    tags: Optional[List[str]] = Field(default=None, description="Freeform tags for grouping")
    # Legacy single-pair support (backward compat)
    source_config: Optional[DatabaseConfig] = None
    target_config: Optional[DatabaseConfig] = None
    # New: multiple DB pairs
    db_pairs: Optional[List[DBPair]] = Field(default=None, description="Multiple source→target DB pairs under one project")
    # Optional team member invites created alongside the project
    members: Optional[List[ProjectMemberInviteInput]] = Field(default=None)


class ProjectResponse(BaseModel):
    id: int
    user_id: int
    name: str
    description: Optional[str] = None
    client: Optional[str] = None
    tags: Optional[List[str]] = None
    source_config: Dict[str, Any]
    target_config: Dict[str, Any]
    db_pairs: Optional[List[Dict[str, Any]]] = None
    created_at: str
    latest_report_id: Optional[int] = None
    status: Optional[str] = None
    last_run: Optional[str] = None
    scan_count: Optional[int] = 0
    my_project_role: Optional[str] = None
    my_permissions: Optional[List[str]] = None


# ==================== DB Dump Models ====================

class DumpRequest(BaseModel):
    db_config: DatabaseConfig = Field(..., description="Database to dump")
    dump_type: str = Field(
        default="schema_only",
        description="schema_only | schema_master_data | schema_complete_data"
    )
    dump_name: str = Field(..., min_length=2, max_length=150, description="Name for this dump artifact")
    dump_version: str = Field(default="v1.0.0", description="Semantic version label, e.g. v2.3.1")
    selected_tables: Optional[List[str]] = Field(default=None, description="Restrict dump to specific tables")
    master_data_tables: Optional[List[str]] = Field(default=None, description="Tables whose rows to include for schema_master_data")
    include_drop_statements: bool = Field(default=True, description="Prepend DROP TABLE IF EXISTS before CREATE")
    include_comments: bool = Field(default=True, description="Include header comments in SQL file")
    project_id: Optional[int] = Field(default=None, description="Optionally associate dump with a project")


class DumpRecord(BaseModel):
    id: int
    project_id: Optional[int] = None
    user_id: int
    dump_name: str
    dump_version: str
    dump_type: str
    engine: str
    database_name: str
    host: str
    file_path: str
    file_size_kb: Optional[float] = None
    tables_included: Optional[int] = None
    rows_included: Optional[int] = None
    status: str
    created_at: str


# ==================== Comparison & Scope Models ====================

class ComparisonRunRequest(BaseModel):
    project_id: Optional[int] = None
    name: Optional[str] = "Ad-hoc Comparison"
    source_config: Optional[DatabaseConfig] = None
    target_config: Optional[DatabaseConfig] = None
    scan_type: str = Field(default="schema", description="schema, master_data, full")
    selected_tables: Optional[List[str]] = Field(default=None, description="Selective tables for master_data scan")


class TableListRequest(BaseModel):
    config: DatabaseConfig


# ==================== Migration Models ====================

class MigrationGenerateRequest(BaseModel):
    report_id: int
    safety_mode: str = Field(default="safe", description="safe, standard, destructive")


class MigrationExecuteRequest(BaseModel):
    report_id: Optional[int] = None
    target_config: Optional[DatabaseConfig] = None
    statements: Optional[List[str]] = None
    selected_statements: Optional[List[str]] = None
    target_db_confirmation: Optional[str] = ""
    dry_run: bool = True

    def get_statements(self) -> List[str]:
        return self.statements or self.selected_statements or []


# ==================== Dump Import Models ====================

class DumpImportByIdRequest(BaseModel):
    target_config: DatabaseConfig
    dry_run: bool = True
    stop_on_error: bool = True
    target_db_confirmation: Optional[str] = ""


class DumpImportLogItem(BaseModel):
    index: int
    success: bool
    dry_run: bool
    statement: str
    rows_affected: int = 0
    duration_ms: float = 0.0
    error: Optional[str] = None
    message: str


class DumpImportResponse(BaseModel):
    success: bool
    dry_run: bool
    target_engine: str
    target_database: str
    total_statements: int
    executed_count: int
    failed_count: int
    rows_affected: int
    duration_ms: float
    execution_log: List[DumpImportLogItem]
    truncated_log: bool = False
