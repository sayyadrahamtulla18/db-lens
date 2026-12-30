import { Component, inject, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, RouterModule } from '@angular/router';
import { ProjectService } from '../../core/services/project.service';
import { NotificationService } from '../../core/services/notification.service';
import { ModalComponent } from '../../shared/components/modal/modal.component';
import { MigrationHistoryRecord, MigrationLogItem } from '../../core/models/project.models';
import { SanitizeInputDirective } from '../../core/directives/sanitize-input.directive';

interface MigrationStatement {
  id: number;
  type: 'CREATE_TABLE' | 'ADD_COLUMN' | 'MODIFY_COLUMN' | 'INSERT_DATA' | 'ADD_CONSTRAINT';
  sql: string;
  table: string;
  risk: 'LOW' | 'MEDIUM' | 'HIGH';
  selected: boolean;
  status: 'PENDING' | 'EXECUTING' | 'SUCCESS' | 'FAILED';
}

@Component({
  selector: 'app-execution',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterModule, ModalComponent, SanitizeInputDirective],
  templateUrl: './execution.component.html',
  styleUrl: './execution.component.css'
})
export class ExecutionComponent implements OnInit {
  private route = inject(ActivatedRoute);
  private projectService = inject(ProjectService);
  private notificationService = inject(NotificationService);

  activeTab: 'staged' | 'history' = 'staged';
  reportId = 1;
  targetDatabaseName = 'Target Database';
  confirmDbInput = '';
  isModalOpen = false;
  isExecuting = false;
  isDryRun = false;
  copySuccess = false;
  copyScriptSuccess = false;

  statements: MigrationStatement[] = [];
  activeStatement: MigrationStatement | null = null;
  consoleLogs: { time: string; level: string; message: string }[] = [];

  // Migration History State
  migrationHistory: MigrationHistoryRecord[] = [];
  isLoadingHistory = false;
  historySearchQuery = '';
  selectedHistoryRecord: MigrationHistoryRecord | null = null;
  historyModalTab: 'sql' | 'logs' = 'sql';
  deleteTargetHistory: MigrationHistoryRecord | null = null;
  isDeletingHistory = false;

  ngOnInit(): void {
    const id = this.route.snapshot.paramMap.get('id');
    const queryReportId = this.route.snapshot.queryParamMap.get('reportId');
    const tabParam = this.route.snapshot.queryParamMap.get('tab');

    if (id) {
      this.reportId = parseInt(id, 10) || 1;
    } else if (queryReportId) {
      this.reportId = parseInt(queryReportId, 10) || 1;
    }

    if (tabParam === 'history') {
      this.activeTab = 'history';
    }

    this.loadMigrationStatements();
    this.loadMigrationHistory();
  }

  switchTabToHistory(): void {
    this.activeTab = 'history';
    this.loadMigrationHistory();
  }

  loadMigrationStatements(): void {
    this.addLog('INFO', `Loading target database configuration and remediation plan for report #${this.reportId}...`);

    this.projectService.getReport(this.reportId).subscribe({
      next: (rep) => {
        if (rep?.target) {
          this.targetDatabaseName = rep.target.database || rep.target.schema || 'Target Database';
        }
      },
      error: () => {}
    });

    this.projectService.generateMigration(this.reportId, 'standard').subscribe({
      next: (res) => {
        const rawList = res.statements || [];
        this.statements = rawList.map((s: any, idx: number) => {
          let stmtType: MigrationStatement['type'] = 'MODIFY_COLUMN';
          const sql = (s.sql || s.statement || '').trim();
          const sqlUpper = sql.toUpperCase();
          if (sqlUpper.startsWith('CREATE TABLE')) stmtType = 'CREATE_TABLE';
          else if (sqlUpper.startsWith('INSERT')) stmtType = 'INSERT_DATA';
          else if (sqlUpper.includes('ADD CONSTRAINT') || sqlUpper.includes('REFERENCES') || sqlUpper.startsWith('CREATE INDEX')) stmtType = 'ADD_CONSTRAINT';
          else if (sqlUpper.includes('ADD (')) stmtType = 'ADD_COLUMN';

          let risk: MigrationStatement['risk'] = 'LOW';
          if (s.level === 'destructive' || sqlUpper.startsWith('DROP')) risk = 'HIGH';
          else if (s.level === 'standard' || sqlUpper.includes('MODIFY')) risk = 'MEDIUM';

          return {
            id: idx + 1,
            type: stmtType,
            sql: sql,
            table: s.table || 'SCHEMA',
            risk: risk,
            selected: true,
            status: 'PENDING'
          };
        });

        if (this.statements.length > 0) {
          this.activeStatement = this.statements[0];
          this.addLog('INFO', `Successfully compiled ${this.statements.length} migration statements from DB-Lens engine.`);
        } else {
          this.addLog('INFO', 'Target schema is completely in sync with source. Zero migration actions needed.');
        }
      },
      error: (err) => {
        this.addLog('ERROR', `Failed to generate migration statements: ${err?.error?.detail || err?.message || 'Server error'}`);
      }
    });
  }

  loadMigrationHistory(): void {
    this.isLoadingHistory = true;
    this.projectService.getMigrationHistory().subscribe({
      next: (records) => {
        this.migrationHistory = records || [];
        this.isLoadingHistory = false;
      },
      error: (err) => {
        this.isLoadingHistory = false;
        console.error('Failed to load migration history', err);
      }
    });
  }

  selectActiveStatement(stmt: MigrationStatement): void {
    this.activeStatement = stmt;
  }

  getSelectedCount(): number {
    return this.statements.filter(s => s.selected).length;
  }

  selectAll(select: boolean): void {
    this.statements.forEach(s => s.selected = select);
  }

  copySql(): void {
    if (this.activeStatement) {
      navigator.clipboard.writeText(this.activeStatement.sql);
      this.copySuccess = true;
      setTimeout(() => this.copySuccess = false, 2000);
      this.addLog('INFO', 'SQL copied to clipboard.');
    }
  }

  openConfirmModal(): void {
    this.confirmDbInput = '';
    this.isModalOpen = true;
  }

  executeRemediation(): void {
    this.isModalOpen = false;
    this.isExecuting = true;
    this.consoleLogs = [];

    const selectedStmts = this.statements.filter(s => s.selected);
    if (selectedStmts.length === 0) {
      this.isExecuting = false;
      return;
    }

    selectedStmts.forEach(s => s.status = 'EXECUTING');
    this.addLog('INFO', `Dispatched ${selectedStmts.length} statements to DB-Lens execution engine for target [${this.targetDatabaseName}]...`);

    const sqlList = selectedStmts.map(s => s.sql);
    this.projectService.executeMigration(this.reportId, sqlList, this.isDryRun, this.confirmDbInput).subscribe({
      next: (res) => {
        this.isExecuting = false;
        const log = res.execution_log || [];
        log.forEach((item: any, idx: number) => {
          if (idx < selectedStmts.length) {
            selectedStmts[idx].status = item.success ? 'SUCCESS' : 'FAILED';
            const lvl = item.success ? 'SUCCESS' : 'ERROR';
            const detail = item.error ? `Error: ${item.error}` : (item.message || (item.success ? 'Executed successfully.' : 'Execution failed.'));
            this.addLog(lvl, `Statement #${selectedStmts[idx].id} (${selectedStmts[idx].type} on ${selectedStmts[idx].table}): ${detail}`);
          }
        });
        const modeLabel = res.dry_run ? 'DRY RUN simulation' : 'LIVE remediation batch';
        this.addLog(res.failed_count > 0 ? 'ERROR' : 'SUCCESS', `${modeLabel} completed: ${res.executed_count || 0} succeeded, ${res.failed_count || 0} failed.`);
        if ((res.failed_count || 0) > 0) {
          this.notificationService.notifyError(
            'DB Migration Completed with Errors',
            `${modeLabel} on ${this.targetDatabaseName}: ${res.executed_count || 0} succeeded, ${res.failed_count} failed.`,
            'migration',
            `/execution/${this.reportId}`
          );
        } else {
          this.notificationService.notifySuccess(
            res.dry_run ? 'Migration Dry-Run Passed' : 'DB Migration Completed',
            `${modeLabel} on ${this.targetDatabaseName}: ${res.executed_count || 0} statements succeeded.`,
            'migration',
            `/execution/${this.reportId}`
          );
        }
        // Refresh history so the newly executed run appears in the History tab!
        this.loadMigrationHistory();
      },
      error: (err) => {
        this.isExecuting = false;
        selectedStmts.forEach(s => s.status = 'FAILED');
        const msg = err?.error?.detail || err?.message || 'Server error';
        this.addLog('ERROR', `Remediation execution failed: ${msg}`);
        this.notificationService.notifyError(
          'DB Migration Failed',
          `Execution on ${this.targetDatabaseName} failed: ${msg}`,
          'migration',
          `/execution/${this.reportId}`
        );
      }
    });
  }

  private addLog(level: string, message: string): void {
    const time = new Date().toLocaleTimeString();
    this.consoleLogs.push({ time, level, message });
  }

  // ==============================================================
  // HISTORY TAB LOGIC & HELPERS
  // ==============================================================

  get filteredHistory(): MigrationHistoryRecord[] {
    if (!this.historySearchQuery.trim()) {
      return this.migrationHistory;
    }
    const q = this.historySearchQuery.toLowerCase().trim();
    return this.migrationHistory.filter(h => 
      (h.target_database && h.target_database.toLowerCase().includes(q)) ||
      (h.target_engine && h.target_engine.toLowerCase().includes(q)) ||
      (h.project_name && h.project_name.toLowerCase().includes(q)) ||
      (h.id && h.id.toString().includes(q))
    );
  }

  getTotalStatementsExecuted(): number {
    return this.migrationHistory.reduce((acc, h) => acc + (h.executed_count || 0), 0);
  }

  getSuccessRate(): number {
    const total = this.migrationHistory.reduce((acc, h) => acc + (h.total_statements || 0), 0);
    if (total === 0) return 100;
    const executed = this.getTotalStatementsExecuted();
    return Math.round((executed / total) * 100);
  }

  getEngineBadgeClass(engine: string): string {
    const e = (engine || '').toUpperCase();
    if (e.includes('ORACLE')) return 'badge-oracle';
    if (e.includes('POSTGRES')) return 'badge-postgres';
    if (e.includes('MYSQL')) return 'badge-mysql';
    if (e.includes('SQL') || e.includes('MSSQL')) return 'badge-mssql';
    return 'badge-postgres';
  }

  viewHistoryDetail(record: MigrationHistoryRecord): void {
    this.isLoadingHistory = true;
    this.projectService.getMigrationHistoryDetail(record.id).subscribe({
      next: (detail) => {
        this.selectedHistoryRecord = detail;
        this.historyModalTab = 'sql';
        this.isLoadingHistory = false;
      },
      error: () => {
        this.selectedHistoryRecord = record;
        this.historyModalTab = 'sql';
        this.isLoadingHistory = false;
      }
    });
  }

  getFullSqlText(record: MigrationHistoryRecord | null): string {
    if (!record || !record.statements || record.statements.length === 0) {
      return '-- No SQL statements recorded for this migration run.';
    }
    const header = [
      '-- ============================================================================',
      `-- DB-Lens Applied Migration Script (Run #${record.id})`,
      `-- Target Engine:   ${record.target_engine}`,
      `-- Target Database: ${record.target_database}`,
      `-- Executed At:     ${record.created_at}`,
      `-- Statements:      ${record.executed_count} succeeded / ${record.total_statements} total`,
      `-- Execution Mode:  ${record.dry_run ? 'DRY RUN (Simulated)' : 'LIVE EXECUTION (Catalog Applied)'}`,
      '-- ============================================================================',
      ''
    ].join('\n');

    return header + record.statements.join('\n\n');
  }

  copyFullScript(sqlText: string): void {
    navigator.clipboard.writeText(sqlText);
    this.copyScriptSuccess = true;
    setTimeout(() => this.copyScriptSuccess = false, 2000);
  }

  downloadSqlScript(record: MigrationHistoryRecord): void {
    const sqlText = this.getFullSqlText(record);
    const blob = new Blob([sqlText], { type: 'text/sql;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `migration_run_${record.id}_${record.target_database || 'target'}.sql`;
    a.click();
    URL.revokeObjectURL(url);
  }

  openDeleteHistoryModal(record: MigrationHistoryRecord): void {
    this.deleteTargetHistory = record;
  }

  confirmDeleteHistory(): void {
    if (!this.deleteTargetHistory) return;
    this.isDeletingHistory = true;
    this.projectService.deleteMigrationHistory(this.deleteTargetHistory.id).subscribe({
      next: () => {
        this.migrationHistory = this.migrationHistory.filter(h => h.id !== this.deleteTargetHistory?.id);
        this.deleteTargetHistory = null;
        this.isDeletingHistory = false;
      },
      error: (err) => {
        this.isDeletingHistory = false;
        alert(err?.error?.detail || 'Failed to remove migration run record');
      }
    });
  }
}
