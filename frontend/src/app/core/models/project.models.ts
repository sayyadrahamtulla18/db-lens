import { DatabaseConnection } from './schema.models';

export interface DBPair {
  pair_name: string;
  source_config: DatabaseConnection;
  target_config: DatabaseConnection;
}

export interface Project {
  id: number;
  user_id?: number;
  name: string;
  description?: string;
  client?: string;
  tags?: string[];
  source_config: DatabaseConnection;
  target_config: DatabaseConnection;
  db_pairs?: DBPair[];
  created_at: string;
  last_run?: string;
  status?: 'SYNCED' | 'DRIFT_DETECTED' | 'FAILED' | 'PENDING';
  drift_count?: number;
  latest_report_id?: number;
  scan_count?: number;
  my_project_role?: string;
  my_permissions?: string[];
}

export interface DumpRecord {
  id: number;
  project_id?: number;
  user_id: number;
  dump_name: string;
  dump_version: string;
  dump_type: 'schema_only' | 'schema_master_data' | 'schema_complete_data';
  engine: string;
  database_name: string;
  host: string;
  file_path: string;
  file_size_kb?: number;
  tables_included?: number;
  rows_included?: number;
  status: 'pending' | 'completed' | 'failed';
  created_at: string;
}

export interface ComparisonRunSummary {
  id: number;
  project_id?: number;
  project_name: string;
  scan_type: string;
  status?: string;
  source_type: string;
  target_type: string;
  created_at: string;
  metrics: {
    total_tables: number;
    matching_tables?: number;
    differing_tables?: number;
    source_only_tables?: number;
    target_only_tables?: number;
    missing_tables?: number;
    extra_tables?: number;
    missing_columns?: number;
    extra_columns?: number;
    type_mismatches?: number;
    modified_columns?: number;
    data_mismatches?: number;
    rows_scanned?: number;
  };
}

export interface PaginatedReports {
  items: ComparisonRunSummary[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  has_next: boolean;
  has_prev: boolean;
}

export interface MigrationLogItem {
  success: boolean;
  statement: string;
  message?: string;
  latency_ms?: number;
  error?: string;
}

export interface MigrationHistoryRecord {
  id: number;
  report_id?: number;
  project_id?: number;
  project_name?: string;
  target_engine: string;
  target_database: string;
  total_statements: number;
  executed_count: number;
  failed_count: number;
  dry_run: boolean;
  statements: string[];
  execution_log?: MigrationLogItem[];
  created_at: string;
}

export interface DumpImportLogItem {
  index: number;
  success: boolean;
  dry_run: boolean;
  statement: string;
  rows_affected: number;
  duration_ms: number;
  error?: string;
  message: string;
}

export interface DumpImportResult {
  success: boolean;
  dry_run: boolean;
  target_engine: string;
  target_database: string;
  total_statements: number;
  executed_count: number;
  failed_count: number;
  rows_affected: number;
  duration_ms: number;
  execution_log: DumpImportLogItem[];
  truncated_log: boolean;
}

