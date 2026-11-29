import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import { Project, ComparisonRunSummary, PaginatedReports, DBPair, DumpRecord, MigrationHistoryRecord } from '../models/project.models';
import { DatabaseConnection } from '../models/schema.models';
import { getEngineApiBase } from '../config/api-endpoints';

@Injectable({
  providedIn: 'root'
})
export class ProjectService {
  private http = inject(HttpClient);
  private baseUrl = getEngineApiBase();

  getProjects(): Observable<Project[]> {
    return this.http.get<Project[]>(`${this.baseUrl}/projects`);
  }

  getProject(id: number): Observable<Project> {
    return this.http.get<Project>(`${this.baseUrl}/projects/${id}`);
  }

  createProject(payload: {
    name: string;
    description?: string;
    client?: string;
    tags?: string[];
    source?: DatabaseConnection;
    target?: DatabaseConnection;
    db_pairs?: DBPair[];
  }): Observable<Project> {
    const body: any = { name: payload.name };
    if (payload.description) body.description = payload.description;
    if (payload.client) body.client = payload.client;
    if (payload.tags?.length) body.tags = payload.tags;

    if (payload.db_pairs?.length) {
      body.db_pairs = payload.db_pairs.map(p => ({
        pair_name: p.pair_name,
        source_config: this.toEngineConfig(p.source_config as any),
        target_config: this.toEngineConfig(p.target_config as any),
      }));
    } else {
      body.source_config = this.toEngineConfig(payload.source);
      body.target_config = this.toEngineConfig(payload.target);
    }
    return this.http.post<Project>(`${this.baseUrl}/projects`, body);
  }

  updateProject(id: number, payload: {
    name: string;
    description?: string;
    client?: string;
    tags?: string[];
    source?: DatabaseConnection;
    target?: DatabaseConnection;
    db_pairs?: DBPair[];
  }): Observable<Project> {
    const body: any = { name: payload.name };
    if (payload.description !== undefined) body.description = payload.description;
    if (payload.client !== undefined) body.client = payload.client;
    if (payload.tags) body.tags = payload.tags;
    if (payload.db_pairs?.length) {
      body.db_pairs = payload.db_pairs.map(p => ({
        pair_name: p.pair_name,
        source_config: this.toEngineConfig(p.source_config as any),
        target_config: this.toEngineConfig(p.target_config as any),
      }));
    } else {
      body.source_config = this.toEngineConfig(payload.source);
      body.target_config = this.toEngineConfig(payload.target);
    }
    return this.http.patch<Project>(`${this.baseUrl}/projects/${id}`, body);
  }

  testConnection(conn: DatabaseConnection): Observable<any> {
    return this.http.post<any>(`${this.baseUrl}/projects/test-connection`, this.toEngineConfig(conn));
  }

  testDualConnection(source: DatabaseConnection, target: DatabaseConnection): Observable<{
    source: { success: boolean; message: string; response_time_ms?: number };
    target: { success: boolean; message: string; response_time_ms?: number };
  }> {
    return this.http.post<any>(`${this.baseUrl}/projects/test-dual-connection`, {
      source: this.toEngineConfig(source),
      target: this.toEngineConfig(target)
    });
  }

  getReports(page?: number, pageSize: number = 5, search?: string, status?: string): Observable<any> {
    if (page !== undefined) {
      let params = `?page=${page}&page_size=${pageSize}`;
      if (search && search.trim()) params += `&search=${encodeURIComponent(search.trim())}`;
      if (status && status.trim()) params += `&status=${encodeURIComponent(status.trim())}`;
      return this.http.get<PaginatedReports>(`${this.baseUrl}/reports${params}`);
    }
    return this.http.get<ComparisonRunSummary[]>(`${this.baseUrl}/reports`);
  }

  getReport(id: number): Observable<any> {
    return this.http.get<any>(`${this.baseUrl}/reports/${id}`);
  }

  /** Maps Angular DatabaseConnection (uses `type`) → Python DatabaseConfig (uses `engine`) */
  private toEngineConfig(conn: DatabaseConnection | undefined): any {
    if (!conn) return undefined;
    const typeToEngine: Record<string, string> = {
      MYSQL: 'mysql',
      POSTGRESQL: 'postgresql',
      ORACLE: 'oracle',
      SQL_SERVER: 'sqlserver'
    };
    const rawType = (conn.type || (conn as any).engine || 'mysql').toUpperCase();
    const engine = typeToEngine[rawType] || ((conn as any).engine || 'mysql').toLowerCase();
    return {
      engine,
      host: conn.host,
      port: conn.port,
      database: conn.database,
      username: conn.username,
      password: conn.password || '',
      schema: (conn as any).schema || undefined
    };
  }

  runComparison(payload: {
    projectId?: number;
    name?: string;
    sourceConfig?: DatabaseConnection;
    targetConfig?: DatabaseConnection;
    scanType: string;
    selectedTables?: string[];
  }): Observable<any> {
    return this.http.post<any>(`${this.baseUrl}/comparisons/run`, {
      project_id: payload.projectId,
      name: payload.name,
      source_config: this.toEngineConfig(payload.sourceConfig),
      target_config: this.toEngineConfig(payload.targetConfig),
      scan_type: payload.scanType,
      selected_tables: payload.selectedTables
    });
  }

  generateMigration(reportId: number, safetyMode = 'safe'): Observable<any> {
    return this.http.post<any>(`${this.baseUrl}/migrations/generate`, {
      report_id: reportId,
      safety_mode: safetyMode
    });
  }

  executeMigration(
    reportId: number,
    selectedStatements: string[],
    dryRun: boolean = false,
    targetDbConfirmation: string = ''
  ): Observable<any> {
    return this.http.post<any>(`${this.baseUrl}/migrations/execute`, {
      report_id: reportId,
      selected_statements: selectedStatements,
      dry_run: dryRun,
      target_db_confirmation: targetDbConfirmation
    });
  }

  getMigrationHistory(reportId?: number, projectId?: number): Observable<MigrationHistoryRecord[]> {
    let url = `${this.baseUrl}/migrations/history`;
    const params: string[] = [];
    if (reportId) params.push(`report_id=${reportId}`);
    if (projectId) params.push(`project_id=${projectId}`);
    if (params.length) url += `?${params.join('&')}`;
    return this.http.get<MigrationHistoryRecord[]>(url);
  }

  getMigrationHistoryDetail(id: number): Observable<MigrationHistoryRecord> {
    return this.http.get<MigrationHistoryRecord>(`${this.baseUrl}/migrations/history/${id}`);
  }

  deleteMigrationHistory(id: number): Observable<any> {
    return this.http.delete<any>(`${this.baseUrl}/migrations/history/${id}`);
  }

  deleteProject(id: number): Observable<any> {
    return this.http.delete<any>(`${this.baseUrl}/projects/${id}`);
  }

  deleteReport(id: number): Observable<any> {
    return this.http.delete<any>(`${this.baseUrl}/reports/${id}`);
  }

  getProjectReports(projectId: number): Observable<any[]> {
    return this.http.get<any[]>(`${this.baseUrl}/projects/${projectId}/reports`);
  }

  // ==================== Dump Methods ====================

  createDump(payload: {
    db_config: DatabaseConnection;
    dump_type: string;
    dump_name: string;
    dump_version: string;
    selected_tables?: string[];
    include_drop_statements?: boolean;
    include_comments?: boolean;
    project_id?: number;
  }): Observable<DumpRecord> {
    return this.http.post<DumpRecord>(`${this.baseUrl}/dumps`, {
      db_config: this.toEngineConfig(payload.db_config),
      dump_type: payload.dump_type,
      dump_name: payload.dump_name,
      dump_version: payload.dump_version,
      selected_tables: payload.selected_tables,
      include_drop_statements: payload.include_drop_statements ?? true,
      include_comments: payload.include_comments ?? true,
      project_id: payload.project_id,
    });
  }

  getDumps(projectId?: number): Observable<DumpRecord[]> {
    const url = projectId
      ? `${this.baseUrl}/dumps?project_id=${projectId}`
      : `${this.baseUrl}/dumps`;
    return this.http.get<DumpRecord[]>(url);
  }

  getDump(id: number): Observable<DumpRecord> {
    return this.http.get<DumpRecord>(`${this.baseUrl}/dumps/${id}`);
  }

  getDumpDownloadUrl(id: number): string {
    return `${this.baseUrl}/dumps/${id}/download`;
  }

  deleteDump(id: number): Observable<any> {
    return this.http.delete<any>(`${this.baseUrl}/dumps/${id}`);
  }
}
