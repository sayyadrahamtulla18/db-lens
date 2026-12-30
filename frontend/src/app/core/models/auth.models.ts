export interface User {
  id: number;
  username: string;
  email: string;
  role?: string;
  display_name?: string;
  avatar_url?: string;
  custom_permissions?: string[];
  allowed_project_ids?: number[];
  created_at?: string;
  project_count?: number;
  scan_count?: number;
}

export interface ProjectMember {
  id: number;
  project_id: number;
  user_id: number;
  username: string;
  email: string;
  display_name?: string;
  avatar_url?: string;
  project_role: string;
  permissions: string[];
  created_at: string;
}

export interface ProjectMemberInvite {
  user_id?: number;
  username_or_email?: string;
  username?: string;
  email?: string;
  project_role: string;
  permissions?: string[];
}

export const PROJECT_ROLE_OPTIONS = [
  { key: 'engineer', label: 'Engineer', description: 'Configure DBs, run scans, dumps, imports & migrations' },
  { key: 'analyst', label: 'Analyst', description: 'Read-only Diff Explorer & PDF/Excel/HTML report exports' },
  { key: 'auditor', label: 'Auditor', description: 'Compliance review: drift reports & migration history' },
  { key: 'viewer', label: 'Viewer', description: 'Read-only Diff Explorer & team chat for this project' },
  { key: 'custom', label: 'Custom', description: 'Select exact permissions for this member in this project' }
];

export const PROJECT_PERMISSION_OPTIONS = [
  { key: 'diff_view', label: 'Diff Explorer (Read)', description: 'View schema & data diffs for this project' },
  { key: 'run_scan', label: 'Run Scans / Diffs', description: 'Trigger schema & data comparison scans' },
  { key: 'export_reports', label: 'Export Reports', description: 'Download PDF / Excel / HTML audit reports' },
  { key: 'dump_create', label: 'Take DB Dump', description: 'Generate SQL dumps for this project' },
  { key: 'dump_import', label: 'Import DB Dump', description: 'Restore SQL dumps into project targets' },
  { key: 'migration_dry_run', label: 'Migration Dry-Run', description: 'Simulate SQL migration scripts' },
  { key: 'migration_execute', label: 'Execute Live Migration', description: 'Run live DDL/DML migrations' },
  { key: 'audit_history', label: 'Audit & Migration History', description: 'Review historical drift & execution logs' },
  { key: 'manage_members', label: 'Manage Team Members', description: 'Invite, alter roles, or remove members' },
  { key: 'chat', label: 'Team Chat', description: 'Participate in project team chat' },
  { key: 'file_share', label: 'File & Data Transfer', description: 'Upload and share files/data in project chat' }
];

export interface AdminProjectSummary {
  id: number;
  name: string;
  client?: string;
}

export interface RbacPermissionOption {
  key: string;
  label: string;
  description: string;
}

export const RBAC_PERMISSION_OPTIONS: RbacPermissionOption[] = [
  { key: 'dashboard', label: 'Dashboard', description: 'View workspace overview & project list' },
  { key: 'wizard', label: 'Setup Wizard', description: 'Create projects & configure DB connections' },
  { key: 'dumps', label: 'Take DB Dump', description: 'Generate & download SQL dumps' },
  { key: 'dump_import', label: 'Import DB Dump', description: 'Upload & restore SQL dumps' },
  { key: 'comparison', label: 'Diff Explorer', description: 'Inspect schema & data diffs' },
  { key: 'reports_export', label: 'Export Reports', description: 'Download PDF / Excel / HTML audit reports' },
  { key: 'execution', label: 'Migration Execution', description: 'Run dry-run & live SQL migrations' },
  { key: 'execution_history', label: 'Audit & Migration History', description: 'Review historical migration execution logs' },
  { key: 'admin', label: 'Admin & Users', description: 'Manage user accounts, roles & permissions' }
];

export interface AdminStats {
  total_users: number;
  admin_count: number;
  total_projects: number;
  total_scans: number;
  active_connections: number;
  system_status: string;
}

export interface AdminCreateUserRequest {
  username: string;
  email: string;
  password: string;
  role: string;
  custom_permissions?: string[];
  allowed_project_ids?: number[];
}

export interface LoginRequest {
  username_or_email: string;
  password: string;
}

export interface RegisterRequest {
  username: string;
  email: string;
  password: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: User;
}

