export type DiffScopeType = 'SCHEMA_ONLY' | 'SCHEMA_MASTER_DATA' | 'SCHEMA_COMPLETE_DATA';

export type DiffCategoryType =
  | 'ALL'
  | 'ALL_TABLES'
  | 'MISSING_TABLE'
  | 'EXTRA_TABLE'
  | 'ALL_COLUMNS'
  | 'MISSING_COLUMN'
  | 'EXTRA_COLUMN'
  | 'TYPE_DRIFT'
  | 'ALL_DATA'
  | 'VALUE_MISMATCH'
  | 'MISSING_ROW'
  | 'EXTRA_ROW';

export type DiffFilterType = DiffCategoryType;

export interface UnifiedTableDiff {
  table: string;
  status: 'MISSING_ON_TARGET' | 'EXTRA_ON_TARGET' | 'DRIFT_DETECTED' | 'SYNCED';
  sourceEngine: string;
  targetEngine: string;
  sourceColsCount: number;
  targetColsCount: number;
  primaryKey: string;
  columnDriftsCount: number;
  dataDriftsCount: number;
  assessment: string;
  statement?: string;
}

export interface UnifiedColumnDiff {
  table: string;
  column: string;
  sourceType: string | null;
  targetType: string | null;
  driftType: 'Missing Column' | 'Extra Column' | 'Type Drift' | 'Constraint Drift';
  compat: 'AUTO_CONVERTIBLE' | 'NARROWING_RISK' | 'UNSUPPORTED' | 'TARGET_ONLY';
  statement?: string;
}

export interface DataDiffItem {
  table: string;
  pk: string;
  sourceVal: string;
  targetVal: string;
  reason: string;
  type: 'VALUE_MISMATCH' | 'MISSING_ROW' | 'EXTRA_ROW';
  statement?: string;
}
