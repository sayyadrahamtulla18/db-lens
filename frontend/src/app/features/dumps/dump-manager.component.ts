import { Component, inject, OnInit, OnDestroy } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ProjectService } from '../../core/services/project.service';
import { NotificationService } from '../../core/services/notification.service';
import { DumpRecord, Project } from '../../core/models/project.models';
import { DatabaseConnection } from '../../core/models/schema.models';
import { interval, Subscription } from 'rxjs';
import { SanitizeInputDirective } from '../../core/directives/sanitize-input.directive';

@Component({
  selector: 'app-dump-manager',
  standalone: true,
  imports: [CommonModule, FormsModule, SanitizeInputDirective],
  templateUrl: './dump-manager.component.html',
  styleUrl: './dump-manager.component.css'
})
export class DumpManagerComponent implements OnInit, OnDestroy {
  projectService = inject(ProjectService);
  private notificationService = inject(NotificationService);
  private trackedPendingDumpIds = new Map<number, number>();

  dumps: DumpRecord[] = [];
  projects: Project[] = [];
  searchQuery = '';
  formCollapsed = false;
  activeTab: 'create' | 'list' = 'create';

  // Master Data selective table picker
  availableTables: string[] = [];
  selectedMasterTables = new Set<string>();
  tableFilterQuery = '';
  loadingTables = false;
  tablesError = '';

  // New Dump Inputs
  dumpName = 'master_db_snapshot';
  dumpVersion = 'v1.0.0';
  dumpType = 'schema_master_data';
  selectedProjectId: number | null = null;
  selectedTablesInput = '';
  includeDropStatements = true;
  includeComments = true;

  // Connection
  connection: DatabaseConnection = {
    type: 'POSTGRESQL',
    host: 'localhost',
    port: 5433,
    database: 'dblens',
    username: 'dblens',
    password: 'dblens'
  };

  // State
  testingConn = false;
  testMsg = '';
  testOk = false;
  generatingDump = false;
  dumpToDelete: DumpRecord | null = null;

  private pollSub: Subscription | null = null;

  ngOnInit(): void {
    this.loadDumps();
    this.loadProjects();
    this.startPolling();
  }

  ngOnDestroy(): void {
    if (this.pollSub) {
      this.pollSub.unsubscribe();
    }
  }

  loadDumps(): void {
    this.projectService.getDumps().subscribe({
      next: (res) => {
        this.dumps = res || [];
      },
      error: (err) => console.error('Error fetching dumps:', err)
    });
  }

  loadProjects(): void {
    this.projectService.getProjects().subscribe({
      next: (res) => {
        this.projects = res || [];
      },
      error: (err) => console.error('Error fetching projects:', err)
    });
  }

  startPolling(): void {
    // Poll every 3 seconds if any dump is pending
    this.pollSub = interval(3000).subscribe(() => {
      const hasPending = this.dumps.some(d => d.status === 'pending') || this.trackedPendingDumpIds.size > 0;
      if (hasPending) {
        this.projectService.getDumps().subscribe({
          next: (res) => {
            const latest = res || [];
            let finishedAny = false;
            for (const d of latest) {
              if (this.trackedPendingDumpIds.has(d.id) && d.status !== 'pending') {
                this.trackedPendingDumpIds.delete(d.id);
                finishedAny = true;
              }
            }
            if (finishedAny) {
              this.notificationService.syncFromBackend();
            }
            this.dumps = latest;
          }
        });
      }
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

  testConnection(): void {
    this.testingConn = true;
    this.testMsg = '';

    // Use testDualConnection with dummy target or direct ping
    this.projectService.testDualConnection(this.connection, this.connection).subscribe({
      next: (res) => {
        this.testingConn = false;
        if (res.source?.success) {
          this.testOk = true;
          this.testMsg = `🟢 Connection successful! Response time: ${res.source.response_time_ms || 0}ms.`;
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

  startDump(): void {
    if (!this.dumpName.trim() || !this.dumpVersion.trim()) return;

    this.generatingDump = true;
    const selectedTables = this.selectedTablesInput.trim()
      ? this.selectedTablesInput.split(',').map(s => s.trim()).filter(Boolean)
      : undefined;

    const masterDataTables =
      this.dumpType === 'schema_master_data' && this.selectedMasterTables.size > 0
        ? Array.from(this.selectedMasterTables)
        : undefined;

    this.projectService.createDump({
      db_config: this.connection,
      dump_type: this.dumpType,
      dump_name: this.dumpName.trim(),
      dump_version: this.dumpVersion.trim(),
      selected_tables: selectedTables,
      master_data_tables: masterDataTables,
      include_drop_statements: this.includeDropStatements,
      include_comments: this.includeComments,
      project_id: this.selectedProjectId || undefined
    }).subscribe({
      next: (res) => {
        this.generatingDump = false;
        if (res.status === 'pending') {
          this.trackedPendingDumpIds.set(res.id, performance.now());
        }
        this.notificationService.syncFromBackend();
        this.dumps.unshift(res);
        this.activeTab = 'list'; // Switch to list view so user sees progress
      },
      error: (err) => {
        this.generatingDump = false;
        const msg = err?.error?.detail || err?.message || 'Server error';
        this.notificationService.notifyError('DB Dump Failed', msg, 'dump', '/dumps');
        alert(`Failed to queue dump: ${msg}`);
      }
    });
  }

  confirmDelete(dump: DumpRecord): void {
    this.dumpToDelete = dump;
  }

  executeDelete(): void {
    if (!this.dumpToDelete) return;
    const id = this.dumpToDelete.id;
    this.projectService.deleteDump(id).subscribe({
      next: () => {
        this.dumps = this.dumps.filter(d => d.id !== id);
        this.dumpToDelete = null;
      },
      error: (err) => {
        alert(`Failed to delete dump: ${err?.error?.detail || err?.message}`);
        this.dumpToDelete = null;
      }
    });
  }

  // Getters & Helpers
  get filteredDumps(): DumpRecord[] {
    if (!this.searchQuery.trim()) return this.dumps;
    const q = this.searchQuery.toLowerCase();
    return this.dumps.filter(d =>
      d.dump_name.toLowerCase().includes(q) ||
      d.dump_version.toLowerCase().includes(q) ||
      d.database_name?.toLowerCase().includes(q) ||
      d.engine?.toLowerCase().includes(q) ||
      d.host?.toLowerCase().includes(q)
    );
  }

  get completedDumpsCount(): number {
    return this.dumps.filter(d => d.status === 'completed').length;
  }

  get pendingDumpsCount(): number {
    return this.dumps.filter(d => d.status === 'pending').length;
  }

  get totalSizeKb(): number {
    return this.dumps.reduce((acc, d) => acc + (d.file_size_kb || 0), 0);
  }

  getEngineBadgeClass(engine: string | undefined): string {
    const e = (engine || '').toLowerCase();
    if (e.includes('postgres')) return 'badge-pg';
    if (e.includes('oracle')) return 'badge-ora';
    if (e.includes('my')) return 'badge-my';
    if (e.includes('sqlserver') || e.includes('mssql')) return 'badge-ms';
    return 'badge-sql';
  }

  getScopeTagClass(type: string | undefined): string {
    if (type === 'schema_only') return 'badge-fast';
    if (type === 'schema_master_data') return 'badge-recommended';
    return 'badge-full';
  }

  formatDumpType(type: string | undefined): string {
    if (type === 'schema_only') return 'Schema Only';
    if (type === 'schema_master_data') return 'Schema + Master Data';
    if (type === 'schema_complete_data') return 'Schema + Complete Data';
    return type || 'Custom';
  }

  loadAvailableTables(): void {
    this.loadingTables = true;
    this.tablesError = '';
    this.projectService.getDatabaseTables(this.connection).subscribe({
      next: (res) => {
        this.loadingTables = false;
        this.availableTables = res?.tables || [];
      },
      error: (err) => {
        this.loadingTables = false;
        this.tablesError = err?.error?.detail || err?.message || 'Failed to fetch tables from database.';
      }
    });
  }

  get filteredAvailableTables(): string[] {
    const q = this.tableFilterQuery.trim().toLowerCase();
    if (!q) return this.availableTables;
    return this.availableTables.filter(t => t.toLowerCase().includes(q));
  }

  toggleMasterTable(table: string): void {
    if (this.selectedMasterTables.has(table)) {
      this.selectedMasterTables.delete(table);
    } else {
      this.selectedMasterTables.add(table);
    }
  }

  selectAllMasterTables(): void {
    for (const t of this.filteredAvailableTables) {
      this.selectedMasterTables.add(t);
    }
  }

  clearMasterTables(): void {
    this.selectedMasterTables.clear();
  }
}
