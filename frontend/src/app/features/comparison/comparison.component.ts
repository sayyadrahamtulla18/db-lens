import { Component, inject, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, RouterModule } from '@angular/router';
import { ProjectService } from '../../core/services/project.service';
import { ExportDropdownComponent } from '../../shared/components/export-dropdown/export-dropdown.component';
import { SanitizeInputDirective } from '../../core/directives/sanitize-input.directive';

import {
  DiffScopeType,
  DiffCategoryType,
  DiffFilterType,
  UnifiedTableDiff,
  UnifiedColumnDiff,
  DataDiffItem,
} from './comparison.models';

export type {
  DiffScopeType,
  DiffCategoryType,
  DiffFilterType,
  UnifiedTableDiff,
  UnifiedColumnDiff,
  DataDiffItem,
};

@Component({
  selector: 'app-comparison',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterModule, ExportDropdownComponent, SanitizeInputDirective],
  templateUrl: './comparison.component.html',
  styleUrl: './comparison.component.css'
})
export class ComparisonComponent implements OnInit {
  private route = inject(ActivatedRoute);
  private projectService = inject(ProjectService);

  reportId = 1;
  reportName = 'Database Comparison Pipeline';
  sourceEngine = 'PostgreSQL';
  targetEngine = 'PostgreSQL';

  // 2-Layer Cascading Filter State
  scopeFilter: DiffScopeType = 'SCHEMA_ONLY';
  initialScope: DiffScopeType = 'SCHEMA_ONLY';
  categoryFilter: DiffCategoryType = 'ALL';
  selectedFilter: DiffCategoryType = 'ALL'; // backward compat
  searchQuery = '';
  copiedStatement: string | null = null;
  scanType: string = 'schema';

  metrics = {
    missing_tables: 0,
    extra_tables: 0,
    missing_columns: 0,
    extra_columns: 0,
    type_mismatches: 0,
    data_mismatches: 0,
    matching_tables: 0,
    total_tables: 0
  };

  // 1. One Unified Table for Tables Related
  tableDiffs: UnifiedTableDiff[] = [];

  // 2. One Unified Table for Columns Related
  columnDiffs: UnifiedColumnDiff[] = [];

  // 3. One Unified Table for Row Data Related
  dataDiffs: DataDiffItem[] = [];

  get isSchemaOnly(): boolean {
    const s = (this.scanType || '').toLowerCase();
    return s.includes('schema') || s === 'structure';
  }

  get hasDataScan(): boolean {
    const s = (this.scanType || '').toLowerCase();
    return s.includes('full') || s.includes('master') || s.includes('data') || (this.dataDiffs && this.dataDiffs.length > 0);
  }

  get isFullScan(): boolean {
    const s = (this.scanType || '').toLowerCase();
    return s.includes('full');
  }

  getScanScopeLabel(): string {
    if (this.isFullScan) return '🔬 Full 360° Scan (Schema + Row Data)';
    if (this.hasDataScan) return '📊 Master Data Scan';
    return '📐 Schema-Only Scan';
  }

  ngOnInit(): void {
    const idParam = this.route.snapshot.paramMap.get('id');
    if (idParam) {
      this.reportId = parseInt(idParam, 10) || 1;
      this.loadReport();
    }
  }

  loadReport(): void {
    this.projectService.getReport(this.reportId).subscribe({
      next: (res) => {
        if (!res) return;
        this.reportName = res.project_name || `Comparison Audit #${this.reportId}`;

        if (res.source) {
          const sEng = res.source.engine || res.source.type || 'Source DB';
          const sVer = res.source.version ? ` ${res.source.version}` : '';
          this.sourceEngine = `${sEng.toUpperCase()}${sVer}`;
        }
        if (res.target) {
          const tEng = res.target.engine || res.target.type || 'Target DB';
          const tVer = res.target.version ? ` ${res.target.version}` : '';
          this.targetEngine = `${tEng.toUpperCase()}${tVer}`;
        }

        if (res.metrics) {
          this.metrics = {
            ...this.metrics,
            ...res.metrics
          };
        }

        this.scanType = (res.scan_type || 'schema').toLowerCase();

        if (this.isFullScan) {
          this.scopeFilter = 'SCHEMA_COMPLETE_DATA';
        } else if (this.hasDataScan) {
          this.scopeFilter = 'SCHEMA_MASTER_DATA';
        } else {
          this.scopeFilter = 'SCHEMA_ONLY';
        }
        this.initialScope = this.scopeFilter;

        const rawSchemaDiffs: any[] = res.schema_diffs || [];
        const rawDataDiffs: any[] = res.data_diffs || [];

        // -------------------------------------------------------------
        // Populate 1: Unified Columns Table (Flattens all column issues)
        // -------------------------------------------------------------
        const allCols: UnifiedColumnDiff[] = [];
        const colIssuesByTable = new Map<string, UnifiedColumnDiff[]>();

        // (a) First, if a table is missing on target and has columns meta, add each column with its table name!
        for (const td of rawSchemaDiffs) {
          if (td.kind === 'table' && td.status === 'missing' && td.source_table_meta?.columns) {
            const tableName = td.object;
            const colsObj = td.source_table_meta.columns;
            for (const cKey of Object.keys(colsObj)) {
              const cMeta = colsObj[cKey];
              const colItem: UnifiedColumnDiff = {
                table: tableName,
                column: cMeta.name || cKey,
                sourceType: (cMeta.data_type || cMeta.raw_type || 'VARCHAR') + (cMeta.is_pk ? ' (PK)' : ''),
                targetType: null,
                driftType: 'Missing Column',
                compat: 'AUTO_CONVERTIBLE',
                statement: `ALTER TABLE ${tableName} ADD COLUMN ${cMeta.name || cKey} ${cMeta.raw_type || cMeta.data_type};`
              };
              allCols.push(colItem);
              if (!colIssuesByTable.has(tableName)) colIssuesByTable.set(tableName, []);
              colIssuesByTable.get(tableName)!.push(colItem);
            }
          }
        }

        // (b) Next, all column and constraint schema diffs
        for (const cd of rawSchemaDiffs) {
          if (cd.kind === 'table') continue;

          const tableName = this.extractTableName(cd);
          const colName = this.extractColumnName(cd);

          let driftType: 'Missing Column' | 'Extra Column' | 'Type Drift' | 'Constraint Drift' = 'Type Drift';
          if (cd.status === 'missing') {
            driftType = cd.kind === 'fk' || cd.kind === 'index' ? 'Constraint Drift' : 'Missing Column';
          } else if (cd.status === 'extra') {
            driftType = 'Extra Column';
          }

          let compat: 'AUTO_CONVERTIBLE' | 'NARROWING_RISK' | 'UNSUPPORTED' | 'TARGET_ONLY' = 'AUTO_CONVERTIBLE';
          if (cd.compat === 'lossy' || cd.compat === 'incompatible') {
            compat = 'NARROWING_RISK';
          } else if (cd.status === 'extra') {
            compat = 'TARGET_ONLY';
          }

          const colItem: UnifiedColumnDiff = {
            table: tableName,
            column: colName,
            sourceType: cd.source_attr || (cd.col_meta?.raw_type || cd.col_meta?.data_type || 'VARCHAR'),
            targetType: cd.target_attr || null,
            driftType,
            compat,
            statement: cd.statement
          };

          allCols.push(colItem);

          if (!colIssuesByTable.has(tableName)) {
            colIssuesByTable.set(tableName, []);
          }
          colIssuesByTable.get(tableName)!.push(colItem);
        }
        this.columnDiffs = allCols;

        // -------------------------------------------------------------
        // Populate 2: Unified Row Data Table
        // -------------------------------------------------------------
        this.dataDiffs = rawDataDiffs.map(dd => {
          let type: 'VALUE_MISMATCH' | 'MISSING_ROW' | 'EXTRA_ROW' = 'VALUE_MISMATCH';
          if (dd.violation === 'missing_on_target') type = 'MISSING_ROW';
          else if (dd.violation === 'extra_on_target') type = 'EXTRA_ROW';

          let srcVal = '';
          let tgtVal = '';
          if (dd.columns_diff) {
            const firstDiffKey = Object.keys(dd.columns_diff)[0];
            if (firstDiffKey) {
              srcVal = `${firstDiffKey}: ${dd.columns_diff[firstDiffKey]?.source ?? ''}`;
              tgtVal = `${firstDiffKey}: ${dd.columns_diff[firstDiffKey]?.target ?? ''}`;
            }
          }

          return {
            table: dd.table || 'UNKNOWN',
            pk: dd.identity || `ID=${dd.id}`,
            sourceVal: srcVal || (type === 'MISSING_ROW' ? 'Row in Source' : 'Target missing'),
            targetVal: tgtVal || (type === 'MISSING_ROW' ? 'NULL (Missing in Target)' : 'Row missing'),
            reason: type === 'MISSING_ROW' ? 'Missing Row in Target' : (type === 'EXTRA_ROW' ? 'Extra Row in Target' : 'Value Discrepancy'),
            type: type,
            statement: dd.statement
          };
        });

        // -------------------------------------------------------------
        // Populate 3: Unified Tables Table (All table-level diffs)
        // -------------------------------------------------------------
        const tablesMap = new Map<string, UnifiedTableDiff>();

        // Missing tables
        for (const d of rawSchemaDiffs) {
          if (d.kind === 'table' && d.status === 'missing') {
            const cols = d.source_table_meta ? Object.keys(d.source_table_meta.columns || {}).length : 5;
            const pk = d.source_table_meta?.primary_key?.[0] || 'id';
            tablesMap.set(d.object, {
              table: d.object,
              status: 'MISSING_ON_TARGET',
              sourceEngine: this.sourceEngine,
              targetEngine: 'Not Created (0 Cols)',
              sourceColsCount: cols,
              targetColsCount: 0,
              primaryKey: pk,
              columnDriftsCount: cols,
              dataDriftsCount: 0,
              assessment: 'Create table on target with indexes and constraints',
              statement: d.statement || `CREATE TABLE ${d.object} (...);`
            });
          }
        }

        // Extra tables
        for (const d of rawSchemaDiffs) {
          if (d.kind === 'table' && d.status === 'extra') {
            tablesMap.set(d.object, {
              table: d.object,
              status: 'EXTRA_ON_TARGET',
              sourceEngine: 'Not in Source',
              targetEngine: this.targetEngine,
              sourceColsCount: 0,
              targetColsCount: d.columns_count || 4,
              primaryKey: '—',
              columnDriftsCount: d.columns_count || 4,
              dataDriftsCount: 0,
              assessment: d.subtitle || 'Unmapped target-only table; recommended to drop or archive',
              statement: d.statement || `DROP TABLE ${d.object};`
            });
          }
        }

        // Common tables with column issues or data issues
        for (const [tName, issues] of colIssuesByTable.entries()) {
          if (!tablesMap.has(tName)) {
            const dCount = this.dataDiffs.filter(dd => dd.table === tName).length;
            tablesMap.set(tName, {
              table: tName,
              status: 'DRIFT_DETECTED',
              sourceEngine: this.sourceEngine,
              targetEngine: this.targetEngine,
              sourceColsCount: issues.length + 3,
              targetColsCount: issues.length + 3 - issues.filter(i => i.driftType === 'Missing Column').length,
              primaryKey: 'PK Defined',
              columnDriftsCount: issues.length,
              dataDriftsCount: dCount,
              assessment: `${issues.length} structural/type drifts requiring synchronization`,
              statement: issues[0]?.statement
            });
          }
        }

        // Data-only mismatch tables
        for (const dd of this.dataDiffs) {
          if (!tablesMap.has(dd.table)) {
            const dCount = this.dataDiffs.filter(d => d.table === dd.table).length;
            tablesMap.set(dd.table, {
              table: dd.table,
              status: 'DRIFT_DETECTED',
              sourceEngine: this.sourceEngine,
              targetEngine: this.targetEngine,
              sourceColsCount: 6,
              targetColsCount: 6,
              primaryKey: 'PK Defined',
              columnDriftsCount: 0,
              dataDriftsCount: dCount,
              assessment: `${dCount} row-level data differences`,
              statement: dd.statement
            });
          }
        }

        this.tableDiffs = Array.from(tablesMap.values());
      },
      error: (err) => {
        console.error('Failed to load report data from DB-Lens engine:', err);
      }
    });
  }

  // Visibility conditions driven by 2-Layer Dropdowns
  shouldShowTablesTable(): boolean {
    return ['ALL', 'ALL_TABLES', 'MISSING_TABLE', 'EXTRA_TABLE'].includes(this.categoryFilter);
  }

  shouldShowColumnsTable(): boolean {
    return ['ALL', 'ALL_COLUMNS', 'MISSING_COLUMN', 'EXTRA_COLUMN', 'TYPE_DRIFT'].includes(this.categoryFilter);
  }

  shouldShowDataTable(): boolean {
    if (this.scopeFilter === 'SCHEMA_ONLY') return false;
    return ['ALL', 'ALL_DATA', 'VALUE_MISMATCH', 'MISSING_ROW', 'EXTRA_ROW'].includes(this.categoryFilter);
  }

  // Event handlers
  onScopeChange(): void {
    if (this.scopeFilter === 'SCHEMA_ONLY') {
      if (['ALL_DATA', 'VALUE_MISMATCH', 'MISSING_ROW', 'EXTRA_ROW'].includes(this.categoryFilter)) {
        this.categoryFilter = 'ALL';
      }
    }
  }

  onCategoryChange(): void {
    this.selectedFilter = this.categoryFilter;
    setTimeout(() => {
      if (['ALL_TABLES', 'MISSING_TABLE', 'EXTRA_TABLE'].includes(this.categoryFilter)) {
        const el = document.getElementById('tables-diff-table');
        if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' });
      } else if (['ALL_COLUMNS', 'MISSING_COLUMN', 'EXTRA_COLUMN', 'TYPE_DRIFT'].includes(this.categoryFilter)) {
        const el = document.getElementById('columns-diff-table');
        if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' });
      } else if (['ALL_DATA', 'VALUE_MISMATCH', 'MISSING_ROW', 'EXTRA_ROW'].includes(this.categoryFilter)) {
        const el = document.getElementById('data-diff-table');
        if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
    }, 50);
  }

  setFilter(filter: DiffCategoryType): void {
    this.categoryFilter = filter;
    this.selectedFilter = filter;
    if (['ALL_DATA', 'VALUE_MISMATCH', 'MISSING_ROW', 'EXTRA_ROW'].includes(filter)) {
      if (this.scopeFilter === 'SCHEMA_ONLY') {
        this.scopeFilter = this.isFullScan ? 'SCHEMA_COMPLETE_DATA' : 'SCHEMA_MASTER_DATA';
      }
    }
    this.onCategoryChange();
  }

  resetFilters(): void {
    this.categoryFilter = 'ALL';
    this.selectedFilter = 'ALL';
    this.scopeFilter = this.initialScope;
    this.searchQuery = '';
  }

  isScopeModified(): boolean {
    return this.scopeFilter !== this.initialScope;
  }

  getScopeDisplayName(): string {
    switch (this.scopeFilter) {
      case 'SCHEMA_ONLY': return 'Schema Diff Only';
      case 'SCHEMA_MASTER_DATA': return 'Schema + Master Data Diff';
      case 'SCHEMA_COMPLETE_DATA': return 'Schema + Complete DB Data Diff';
      default: return 'Schema Only';
    }
  }

  getCategoryDisplayName(): string {
    switch (this.categoryFilter) {
      case 'ALL_TABLES': return 'All Table Diffs';
      case 'MISSING_TABLE': return 'Missing Tables';
      case 'EXTRA_TABLE': return 'Extra Tables';
      case 'ALL_COLUMNS': return 'All Column Diffs';
      case 'MISSING_COLUMN': return 'Missing Columns';
      case 'EXTRA_COLUMN': return 'Extra Columns';
      case 'TYPE_DRIFT': return 'Type Drifts';
      case 'ALL_DATA': return 'All Row Data Diffs';
      case 'VALUE_MISMATCH': return 'Value Mismatches';
      case 'MISSING_ROW': return 'Missing Rows on Target';
      case 'EXTRA_ROW': return 'Extra Rows on Target';
      default: return 'All Differences (Tables + Columns)';
    }
  }

  filterColumnsForTable(tableName: string): void {
    this.searchQuery = tableName;
    this.categoryFilter = 'ALL';
    this.selectedFilter = 'ALL';
    setTimeout(() => {
      const el = document.getElementById('columns-diff-table');
      if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }, 50);
  }

  copyStatement(stmt?: string): void {
    if (!stmt) return;
    navigator.clipboard.writeText(stmt).then(() => {
      this.copiedStatement = stmt;
      setTimeout(() => {
        if (this.copiedStatement === stmt) {
          this.copiedStatement = null;
        }
      }, 2500);
    });
  }

  // Filtered queries for each single table
  getFilteredTableDiffs(): UnifiedTableDiff[] {
    let rows = this.tableDiffs;

    if (this.categoryFilter === 'MISSING_TABLE') {
      rows = rows.filter(r => r.status === 'MISSING_ON_TARGET');
    } else if (this.categoryFilter === 'EXTRA_TABLE') {
      rows = rows.filter(r => r.status === 'EXTRA_ON_TARGET');
    }

    if (this.searchQuery) {
      const q = this.searchQuery.toLowerCase();
      rows = rows.filter(r => r.table.toLowerCase().includes(q) || r.primaryKey.toLowerCase().includes(q));
    }

    return rows;
  }

  getFilteredColumnDiffs(): UnifiedColumnDiff[] {
    let rows = this.columnDiffs;

    if (this.categoryFilter === 'MISSING_COLUMN') {
      rows = rows.filter(r => r.driftType === 'Missing Column');
    } else if (this.categoryFilter === 'EXTRA_COLUMN') {
      rows = rows.filter(r => r.driftType === 'Extra Column');
    } else if (this.categoryFilter === 'TYPE_DRIFT') {
      rows = rows.filter(r => r.driftType === 'Type Drift' || r.driftType === 'Constraint Drift');
    }

    if (this.searchQuery) {
      const q = this.searchQuery.toLowerCase();
      rows = rows.filter(r => r.table.toLowerCase().includes(q) || r.column.toLowerCase().includes(q));
    }

    return rows;
  }

  getFilteredDataDiffs(): DataDiffItem[] {
    let rows = this.dataDiffs;

    if (this.categoryFilter === 'VALUE_MISMATCH') {
      rows = rows.filter(d => d.type === 'VALUE_MISMATCH');
    } else if (this.categoryFilter === 'MISSING_ROW') {
      rows = rows.filter(d => d.type === 'MISSING_ROW');
    } else if (this.categoryFilter === 'EXTRA_ROW') {
      rows = rows.filter(d => d.type === 'EXTRA_ROW');
    }

    if (this.searchQuery) {
      const q = this.searchQuery.toLowerCase();
      rows = rows.filter(d => 
        d.table.toLowerCase().includes(q) || 
        d.pk.toLowerCase().includes(q) || 
        d.reason.toLowerCase().includes(q) ||
        d.sourceVal.toLowerCase().includes(q) ||
        d.targetVal.toLowerCase().includes(q)
      );
    }

    return rows;
  }

  // Helper counts
  countMissingTables(): number {
    return this.tableDiffs.filter(t => t.status === 'MISSING_ON_TARGET').length || this.metrics.missing_tables;
  }

  countExtraTables(): number {
    return this.tableDiffs.filter(t => t.status === 'EXTRA_ON_TARGET').length || this.metrics.extra_tables;
  }

  countMissingCols(): number {
    return this.columnDiffs.filter(c => c.driftType === 'Missing Column').length || this.metrics.missing_columns;
  }

  countExtraCols(): number {
    return this.columnDiffs.filter(c => c.driftType === 'Extra Column').length || this.metrics.extra_columns;
  }

  countTypeDrifts(): number {
    return this.columnDiffs.filter(c => c.driftType === 'Type Drift' || c.driftType === 'Constraint Drift').length || this.metrics.type_mismatches;
  }

  countValueMismatches(): number {
    return this.dataDiffs.filter(d => d.type === 'VALUE_MISMATCH').length;
  }

  countMissingRows(): number {
    return this.dataDiffs.filter(d => d.type === 'MISSING_ROW').length;
  }

  countExtraRows(): number {
    return this.dataDiffs.filter(d => d.type === 'EXTRA_ROW').length;
  }

  getTableStatusLabel(status: string): string {
    switch (status) {
      case 'MISSING_ON_TARGET': return 'MISSING ON TARGET';
      case 'EXTRA_ON_TARGET': return 'EXTRA ON TARGET';
      case 'DRIFT_DETECTED': return 'SCHEMA DRIFTS';
      default: return 'SYNCED';
    }
  }



  extractTableName(cd: any): string {
    if (cd.table) return cd.table;
    if (cd.table_name) return cd.table_name;
    
    const obj = cd.object || '';
    if (obj.includes('.')) {
      const parts = obj.split('.');
      return parts.length >= 2 ? parts[parts.length - 2] : parts[0];
    }
    
    const sub = cd.subtitle || '';
    const mSub = sub.match(/^([a-zA-Z0-9_]+)[\(\.]/);
    if (mSub) return mSub[1];
    
    const stmt = cd.statement || '';
    const mAlter = stmt.match(/ALTER\s+TABLE\s+(?:[a-zA-Z0-9_]+\.)?([a-zA-Z0-9_]+)/i);
    if (mAlter) return mAlter[1];
    
    const mOn = stmt.match(/\bON\s+(?:[a-zA-Z0-9_]+\.)?([a-zA-Z0-9_]+)\s*\(/i);
    if (mOn) return mOn[1];
    
    return 'TABLE';
  }

  extractColumnName(cd: any): string {
    const obj = cd.object || '';
    if (obj.includes('.')) {
      const parts = obj.split('.');
      return parts[parts.length - 1];
    }
    
    if (cd.kind === 'index') {
      const sub = cd.subtitle || '';
      const mSub = sub.match(/\(([a-zA-Z0-9_,\s]+)\)/);
      return mSub ? `${mSub[1]} (INDEX: ${obj})` : `${obj} (INDEX)`;
    }
    
    if (cd.kind === 'fk') {
      const sub = cd.subtitle || '';
      return sub ? `${obj} (${sub})` : `${obj} (FK)`;
    }
    
    return obj;
  }
}
