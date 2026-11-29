export type DatabaseType = 'MYSQL' | 'SQL_SERVER' | 'ORACLE' | 'POSTGRESQL';

export type ComparisonLevel = 'SCHEMA' | 'STRUCTURE' | 'DATA' | 'FULL';

export type ComparisonMode = 'STRICT' | 'COMPATIBLE' | 'STRUCTURAL' | 'FULL';

export type SafeMode = 'SAFE' | 'NORMAL' | 'DESTRUCTIVE';

export type CompatibilityStatus =
  | 'EXACT_MATCH'
  | 'COMPATIBLE'
  | 'COMPATIBLE_WITH_CONVERSION'
  | 'LENGTH_DIFFERENCE'
  | 'PRECISION_DIFFERENCE'
  | 'SCALE_DIFFERENCE'
  | 'INCOMPATIBLE'
  | 'UNKNOWN';

export interface DatabaseConnection {
  host: string;
  port: number;
  username: string;
  password?: string;
  database: string;
  type?: DatabaseType;
  engine?: string;
  schema?: string;
  sidOrServiceName?: string;
  environment?: string;
  databaseVersion?: string;
}

export interface ComparisonPolicy {
  normalizeTypes: boolean;
  ignoreNativeTypeDifference: boolean;
  ignoreLengthDifference: boolean;
  ignorePrecisionDifference: boolean;
  ignoreScaleDifference: boolean;
  compareNullable: boolean;
  compareDefault: boolean;
  compareIndexes: boolean;
  compareForeignKeys: boolean;
  compareConstraints: boolean;
  compareViews: boolean;
  compareSequences: boolean;
  compareTriggers: boolean;
  compareData: boolean;
  batchSize: number;
  maxDataRowsToSample: number;
  safeMode: SafeMode;
  mode: ComparisonMode;
  level: ComparisonLevel;
}

export interface ComparisonRequest {
  source: DatabaseConnection;
  target: DatabaseConnection;
  policy?: ComparisonPolicy;
  level?: ComparisonLevel;
}

export interface SchemaDifference {
  type: string;
  table: string;
  object: string;
  sourceDefinition: string | null;
  targetDefinition: string | null;
  sql: string;
  compatibility?: CompatibilityStatus;
  compatibilityMessage?: string;
}

export interface ColumnDifference {
  columnName: string;
  sourceValue: any;
  targetValue: any;
}

export interface DataDifference {
  schema: string;
  table: string;
  rowKey: string;
  type: 'MATCHED_ROW' | 'MISSING_ROW' | 'EXTRA_ROW' | 'MODIFIED_ROW';
  sourceValues: Record<string, any>;
  targetValues: Record<string, any>;
  changedColumns: ColumnDifference[];
}

export interface DataSummary {
  matchedRows: number;
  missingRows: number;
  extraRows: number;
  modifiedRows: number;
  totalEvaluated: number;
}

export interface ColumnDetailsSummary {
  totalCompared: number;
  identical: number;
  totalDifferences: number;
  missingColumns: number;
  extraColumns: number;
  modifiedColumns: number;
  dataTypeMismatches: number;
  lengthDifferences: number;
  precisionScaleDifferences: number;
  nullableDifferences: number;
  defaultDifferences: number;
}

export interface ComparisonResponse {
  sourceDatabase: string;
  targetDatabase: string;
  sourceDatabaseType?: string;
  targetDatabaseType?: string;
  sourceDatabaseVersion?: string;
  targetDatabaseVersion?: string;
  sourceTableCount: number;
  targetTableCount: number;
  totalObjects?: number;
  matchedCount?: number;
  differentCount?: number;
  sourceOnlyCount?: number;
  targetOnlyCount?: number;
  unsupportedCount?: number;
  missingTables: string[];
  extraTables: string[];
  columnDifferences: SchemaDifference[];
  indexDifferences: SchemaDifference[];
  foreignKeyDifferences: SchemaDifference[];
  constraintDifferences?: SchemaDifference[];
  sequenceDifferences?: SchemaDifference[];
  viewDifferences?: SchemaDifference[];
  triggerDifferences?: SchemaDifference[];
  routineDifferences?: SchemaDifference[];
  unsupportedObjects?: SchemaDifference[];
  versionNotes?: string[];
  dataDifferences?: DataDifference[];
  dataSummary?: DataSummary;
  generatedSql: string[];
  appliedPolicy?: ComparisonPolicy;
  summary?: Record<string, any>;
  columnDetails?: ColumnDetailsSummary;
}

export interface ConnectionTestResult {
  connected?: boolean;
  success?: boolean;
  message: string;
  latencyMs?: number;
  response_time_ms?: number;
  databaseType?: string;
  databaseVersion?: string;
  detectedVersion?: string;
}
