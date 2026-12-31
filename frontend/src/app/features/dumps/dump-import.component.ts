import { Component, inject, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ProjectService } from '../../core/services/project.service';
import { NotificationService } from '../../core/services/notification.service';
import { DumpImportResult, DumpRecord } from '../../core/models/project.models';
import { DatabaseConnection } from '../../core/models/schema.models';
import { SanitizeInputDirective } from '../../core/directives/sanitize-input.directive';

type ImportSourceMode = 'file' | 'sql' | 'existing';

@Component({
  selector: 'app-dump-import',
  standalone: true,
  imports: [CommonModule, FormsModule, SanitizeInputDirective],
  templateUrl: './dump-import.component.html',
  styleUrl: './dump-import.component.css'
})
export class DumpImportComponent implements OnInit {
  private projectService = inject(ProjectService);
  private notificationService = inject(NotificationService);

  sourceMode: ImportSourceMode = 'file';

  // Source inputs
  selectedFile: File | null = null;
  isDragging = false;
  sqlContent = '';
  existingDumps: DumpRecord[] = [];
  selectedExistingDumpId: number | null = null;

  // Target connection
  connection: DatabaseConnection = {
    type: 'POSTGRESQL',
    host: 'localhost',
    port: 5433,
    database: 'dblens',
    username: 'dblens',
    password: 'dblens'
  };

  // Execution options
  dryRun = true;
  stopOnError = true;
  targetDbConfirmation = '';

  // UI state
  testingConn = false;
  testMsg = '';
  testOk = false;
  importing = false;
  errorMsg = '';
  importResult: DumpImportResult | null = null;

  ngOnInit(): void {
    this.loadExistingDumps();
  }

  loadExistingDumps(): void {
    this.projectService.getDumps().subscribe({
      next: (res) => {
        this.existingDumps = (res || []).filter(d => d.status === 'completed');
      },
      error: (err) => console.error('Error fetching existing dumps:', err)
    });
  }

  onEngineChange(): void {
    const t = this.connection.type;
    if (t === 'POSTGRESQL') {
      this.connection.port = 5432;
    } else if (t === 'MYSQL') {
      this.connection.port = 3306;
    } else if (t === 'ORACLE') {
      this.connection.port = 1521;
    } else if (t === 'SQL_SERVER') {
      this.connection.port = 1433;
    }
  }

  onFileSelected(event: Event): void {
    const input = event.target as HTMLInputElement;
    if (input.files && input.files.length > 0) {
      this.selectedFile = input.files[0];
      this.errorMsg = '';
    }
  }

  onDragOver(event: DragEvent): void {
    event.preventDefault();
    this.isDragging = true;
  }

  onDragLeave(event: DragEvent): void {
    event.preventDefault();
    this.isDragging = false;
  }

  onDrop(event: DragEvent): void {
    event.preventDefault();
    this.isDragging = false;
    if (event.dataTransfer?.files && event.dataTransfer.files.length > 0) {
      this.selectedFile = event.dataTransfer.files[0];
      this.errorMsg = '';
    }
  }

  clearFile(): void {
    this.selectedFile = null;
  }

  testConnection(): void {
    this.testingConn = true;
    this.testMsg = '';
    this.projectService.testDualConnection(this.connection, this.connection).subscribe({
      next: (res) => {
        this.testingConn = false;
        if (res.source?.success) {
          this.testOk = true;
          this.testMsg = `🟢 Target connection successful! Response time: ${res.source.response_time_ms || 0}ms.`;
        } else {
          this.testOk = false;
          this.testMsg = `🔴 Connection failed: ${res.source?.message || 'Check host, port and credentials.'}`;
        }
      },
      error: (err) => {
        this.testingConn = false;
        this.testOk = false;
        this.testMsg = `🔴 Connection error: ${err?.error?.detail || err?.message || 'Network unreachable.'}`;
      }
    });
  }

  get expectedTargetName(): string {
    return (this.connection.database || this.connection.schema || '').trim();
  }

  get isConfirmationValid(): boolean {
    if (this.dryRun) return true;
    if (!this.expectedTargetName) return false;
    return this.targetDbConfirmation.trim().toUpperCase() === this.expectedTargetName.toUpperCase();
  }

  get hasValidSource(): boolean {
    if (this.sourceMode === 'file') return !!this.selectedFile;
    if (this.sourceMode === 'sql') return !!this.sqlContent.trim();
    if (this.sourceMode === 'existing') return this.selectedExistingDumpId !== null;
    return false;
  }

  get canExecute(): boolean {
    return !this.importing && this.hasValidSource && this.isConfirmationValid && !!this.connection.host && !!this.expectedTargetName;
  }

  switchToLiveImport(): void {
    this.dryRun = false;
    setTimeout(() => {
      const el = document.getElementById('live-import-confirm');
      el?.scrollIntoView({ behavior: 'smooth', block: 'center' });
      el?.focus();
    }, 50);
  }

  runImport(): void {
    if (!this.canExecute) return;
    this.importing = true;
    this.errorMsg = '';
    this.importResult = null;

    const commonPayload = {
      target_config: this.connection,
      dry_run: this.dryRun,
      stop_on_error: this.stopOnError,
      target_db_confirmation: this.dryRun ? '' : this.targetDbConfirmation.trim(),
    };

    const obs =
      this.sourceMode === 'existing' && this.selectedExistingDumpId !== null
        ? this.projectService.importExistingDump(this.selectedExistingDumpId, commonPayload)
        : this.projectService.importDump({
            ...commonPayload,
            file: this.sourceMode === 'file' ? (this.selectedFile ?? undefined) : undefined,
            sql_content: this.sourceMode === 'sql' ? this.sqlContent : undefined,
          });

    obs.subscribe({
      next: (res) => {
        this.importing = false;
        this.importResult = res;
        if (res.success) {
          this.notificationService.notifySuccess(
            res.dry_run ? 'Dump Dry-Run Passed' : 'DB Dump Imported',
            `${res.total_statements} statements processed for ${res.target_database} (${res.duration_ms} ms).`,
            'import',
            '/dumps/import'
          );
        } else {
          this.notificationService.notifyError(
            'DB Dump Import Failed',
            `${res.failed_count} of ${res.total_statements} statements failed on ${res.target_database}.`,
            'import',
            '/dumps/import'
          );
        }
      },
      error: (err) => {
        this.importing = false;
        const msg = err?.error?.detail || err?.message || 'Failed to import SQL dump.';
        this.errorMsg = msg;
        this.notificationService.notifyError('DB Dump Import Failed', msg, 'import', '/dumps/import');
      }
    });
  }

  formatFileSize(bytes: number): string {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  }
}
