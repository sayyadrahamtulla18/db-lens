import { Component, inject, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { RouterModule, Router } from '@angular/router';
import { FormsModule } from '@angular/forms';
import { ProjectService } from '../../core/services/project.service';
import { AuthService } from '../../core/services/auth.service';
import { NotificationService } from '../../core/services/notification.service';
import { StatusBadgeComponent } from '../../shared/components/status-badge/status-badge.component';
import { Project, ComparisonRunSummary, PaginatedReports } from '../../core/models/project.models';
import {
  PROJECT_PERMISSION_OPTIONS,
  PROJECT_ROLE_OPTIONS,
  ProjectMember,
  User
} from '../../core/models/auth.models';
import { SanitizeInputDirective } from '../../core/directives/sanitize-input.directive';

@Component({
  selector: 'app-dashboard',
  standalone: true,
  imports: [CommonModule, RouterModule, FormsModule, StatusBadgeComponent, SanitizeInputDirective],
  templateUrl: './dashboard.component.html',
  styleUrl: './dashboard.component.css'
})
export class DashboardComponent implements OnInit {
  private projectService = inject(ProjectService);
  private authService = inject(AuthService);
  private router = inject(Router);
  private notificationService = inject(NotificationService);

  readonly projectRoleOptions = PROJECT_ROLE_OPTIONS;
  readonly projectPermissionOptions = PROJECT_PERMISSION_OPTIONS;

  // Manage Project Team Modal state
  teamProject: Project | null = null;
  teamMembers: ProjectMember[] = [];
  isLoadingTeam = false;
  teamError = '';
  teamUserQuery = '';
  teamSearchResults: User[] = [];
  teamSelectedUser: User | null = null;
  teamInviteRole = 'engineer';
  teamCustomPerms: string[] = ['diff_view', 'chat'];
  editingMember: ProjectMember | null = null;
  editMemberRole = 'viewer';
  editMemberPerms: string[] = [];

  projects: Project[] = [];
  reports: ComparisonRunSummary[] = [];
  
  // Re-scan state
  rescanProject: Project | null = null;
  rescanScope: 'schema' | 'structure' | 'full' = 'schema';
  isRescanning = false;
  rescanError = '';
  scanningProjectId: number | null = null;

  // Project History state
  historyProject: Project | null = null;
  historyReports: any[] = [];
  isLoadingHistory = false;

  // Delete Project state
  deleteTargetProject: Project | null = null;
  isDeletingProject = false;
  deleteError = '';

  // Delete Scan Report state (custom modal, no browser alerts!)
  deleteTargetReport: { id: number; projectName?: string } | null = null;
  isDeletingReport = false;
  deleteReportError = '';

  // Backend Pagination & Filtering State
  currentPage = 1;
  pageSize = 5;
  pageSizeInput: number | string = 5;
  private pageSizeDebounceTimer: any;
  totalItems = 0;
  totalPages = 1;
  hasNext = false;
  hasPrev = false;
  searchTerm = '';
  isLoadingReports = false;

  totalDrifts = 0;
  matchingTables = 0;

  ngOnInit(): void {
    this.loadProjects();
    this.loadPaginatedReports();
  }

  loadWorkspaceSummaryStats(): void {
    this.projectService.getReports().subscribe({
      next: (allReports: any) => {
        if (Array.isArray(allReports)) {
          let drifts = 0;
          let matching = 0;
          for (const r of allReports) {
            if (r.metrics) {
              drifts += (r.metrics.missing_columns || 0) + (r.metrics.differing_tables || 0) + (r.metrics.data_mismatches || 0) + (r.metrics.missing_tables || 0) + (r.metrics.extra_tables || 0);
              matching += (r.metrics.matching_tables || 0);
            }
          }
          this.totalDrifts = drifts;
          this.matchingTables = matching;
        }
      }
    });
  }

  loadProjects(): void {
    this.projectService.getProjects().subscribe({
      next: (data) => {
        this.projects = data || [];
      },
      error: (err) => {
        console.error('Error loading projects:', err);
        this.projects = [];
      }
    });
  }

  loadPaginatedReports(): void {
    this.isLoadingReports = true;
    this.projectService.getReports(this.currentPage, this.pageSize, this.searchTerm).subscribe({
      next: (data: any) => {
        this.isLoadingReports = false;
        if (data && data.items) {
          this.reports = data.items;
          this.totalItems = data.total;
          this.totalPages = data.total_pages;
          this.hasNext = data.has_next;
          this.hasPrev = data.has_prev;
        } else if (Array.isArray(data)) {
          this.reports = data;
          this.totalItems = data.length;
          this.totalPages = Math.ceil(data.length / this.pageSize) || 1;
          this.hasNext = this.currentPage < this.totalPages;
          this.hasPrev = this.currentPage > 1;
        } else {
          this.reports = [];
          this.totalItems = 0;
          this.totalPages = 1;
          this.hasNext = false;
          this.hasPrev = false;
        }
        this.calculateStats();
      },
      error: (err) => {
        console.error('Error loading reports:', err);
        this.isLoadingReports = false;
        this.reports = [];
        this.totalItems = 0;
        this.totalPages = 1;
        this.hasNext = false;
        this.hasPrev = false;
        this.calculateStats();
      }
    });
  }

  onPageChange(page: number): void {
    if (page >= 1 && page <= this.totalPages && page !== this.currentPage) {
      this.currentPage = page;
      this.loadPaginatedReports();
    }
  }

  goToPage(page: number): void {
    this.onPageChange(page);
  }

  onPageSizeInput(val: any): void {
    if (this.pageSizeDebounceTimer) {
      clearTimeout(this.pageSizeDebounceTimer);
    }
    const parsed = Number(val);
    if (!Number.isFinite(parsed) || parsed < 1) {
      return;
    }
    this.pageSizeDebounceTimer = setTimeout(() => {
      this.applyPageSize();
    }, 300);
  }

  applyPageSize(): void {
    if (this.pageSizeDebounceTimer) {
      clearTimeout(this.pageSizeDebounceTimer);
      this.pageSizeDebounceTimer = null;
    }
    let parsed = Math.floor(Number(this.pageSizeInput));
    if (!Number.isFinite(parsed) || parsed < 1) {
      parsed = 5;
    } else if (parsed > 500) {
      parsed = 500;
    }
    this.pageSizeInput = parsed;
    if (parsed !== this.pageSize) {
      this.pageSize = parsed;
      this.currentPage = 1;
      this.loadPaginatedReports();
    }
  }

  onPageSizeChange(): void {
    this.applyPageSize();
  }

  onSearchChange(): void {
    this.currentPage = 1;
    this.loadPaginatedReports();
  }

  getStartRange(): number {
    if (this.totalItems === 0) return 0;
    return (this.currentPage - 1) * this.pageSize + 1;
  }

  getEndRange(): number {
    return Math.min(this.currentPage * this.pageSize, this.totalItems);
  }

  getPageNumbers(): number[] {
    const pages: number[] = [];
    const maxVisible = 5;
    let start = Math.max(1, this.currentPage - Math.floor(maxVisible / 2));
    let end = Math.min(this.totalPages, start + maxVisible - 1);

    if (end - start + 1 < maxVisible) {
      start = Math.max(1, end - maxVisible + 1);
    }

    for (let i = start; i <= end; i++) {
      pages.push(i);
    }
    return pages;
  }

  private calculateStats(): void {
    let drifts = 0;
    let matching = 0;
    for (const r of this.reports) {
      if (r.metrics) {
        drifts += (r.metrics.missing_columns || 0) + (r.metrics.differing_tables || 0) + (r.metrics.data_mismatches || 0) + (r.metrics.missing_tables || 0) + (r.metrics.extra_tables || 0);
        matching += (r.metrics.matching_tables || 0);
      }
    }
    this.totalDrifts = drifts;
    this.matchingTables = matching;
  }

  getEngineType(cfg: any, fallback: string): string {
    return (cfg?.type || cfg?.engine || fallback).toUpperCase();
  }

  getEngineClass(cfg: any): string {
    const engine = (cfg?.type || cfg?.engine || '').toLowerCase();
    if (engine.includes('mysql')) return 'engine-mysql';
    if (engine.includes('postgres') || engine.includes('pg')) return 'engine-pg';
    if (engine.includes('oracle')) return 'engine-oracle';
    if (engine.includes('sql') || engine.includes('mssql')) return 'engine-mssql';
    return 'engine-mysql';
  }

  openRescanModal(project: Project): void {
    this.rescanProject = project;
    this.rescanScope = 'schema';
    this.rescanError = '';
  }

  cancelRescan(): void {
    if (this.isRescanning) return;
    this.rescanProject = null;
    this.rescanError = '';
  }

  executeRescan(): void {
    if (!this.rescanProject) return;
    this.isRescanning = true;
    this.rescanError = '';
    this.scanningProjectId = this.rescanProject.id;

    const projectName = this.rescanProject.name;
    const taskKey = `diff-${this.rescanProject.id}-${Date.now()}`;
    const startTs = performance.now();
    this.notificationService.startTaskNotification(
      taskKey,
      'DB Diff In Progress',
      `Running ${this.rescanScope} comparison for "${projectName}"...`,
      'diff',
      '/dashboard',
      25
    );
    this.projectService.runComparison({
      projectId: this.rescanProject.id,
      scanType: this.rescanScope
    }).subscribe({
      next: (res) => {
        this.isRescanning = false;
        this.scanningProjectId = null;
        const reportId = res.report_id || res.id || res.run_id;
        this.rescanProject = null;
        this.loadProjects();
        this.loadPaginatedReports();
        this.loadWorkspaceSummaryStats();
        this.notificationService.completeTaskNotification(
          taskKey,
          true,
          'DB Diff Completed',
          `Comparison scan for "${projectName}" finished successfully.`,
          performance.now() - startTs,
          'diff',
          reportId ? `/comparison/${reportId}` : '/dashboard'
        );
        if (reportId) {
          this.router.navigate(['/comparison', reportId]);
        }
      },
      error: (err) => {
        this.isRescanning = false;
        this.scanningProjectId = null;
        const msg = err?.error?.detail || err?.error?.message || 'Comparison scan failed. Please verify database connectivity.';
        this.rescanError = msg;
        this.notificationService.completeTaskNotification(
          taskKey,
          false,
          'DB Diff Failed',
          `"${projectName}": ${msg}`,
          performance.now() - startTs,
          'diff',
          '/dashboard'
        );
      }
    });
  }

  openHistoryModal(p: Project): void {
    this.historyProject = p;
    this.historyReports = [];
    this.isLoadingHistory = true;
    this.projectService.getProjectReports(p.id).subscribe({
      next: (data) => {
        this.isLoadingHistory = false;
        this.historyReports = data || [];
      },
      error: () => {
        this.isLoadingHistory = false;
        this.historyReports = [];
      }
    });
  }

  closeHistoryModal(): void {
    this.historyProject = null;
    this.historyReports = [];
  }

  launchRescanFromHistory(): void {
    if (!this.historyProject) return;
    const p = this.historyProject;
    this.closeHistoryModal();
    this.openRescanModal(p);
  }

  openDeleteProjectModal(p: Project): void {
    this.deleteTargetProject = p;
    this.deleteError = '';
    this.isDeletingProject = false;
  }

  cancelDeleteProject(): void {
    if (this.isDeletingProject) return;
    this.deleteTargetProject = null;
    this.deleteError = '';
  }

  confirmDeleteProject(): void {
    if (!this.deleteTargetProject) return;
    this.isDeletingProject = true;
    this.deleteError = '';
    const projId = this.deleteTargetProject.id;

    this.projectService.deleteProject(projId).subscribe({
      next: () => {
        this.isDeletingProject = false;
        this.deleteTargetProject = null;
        this.loadProjects();
        this.loadPaginatedReports();
        this.loadWorkspaceSummaryStats();
      },
      error: (err) => {
        this.isDeletingProject = false;
        this.deleteError = err?.error?.detail || err?.error?.message || 'Failed to delete project.';
      }
    });
  }

  openDeleteReportModal(reportId: number, projectName?: string): void {
    this.deleteTargetReport = { id: reportId, projectName };
    this.deleteReportError = '';
    this.isDeletingReport = false;
  }

  cancelDeleteReport(): void {
    if (this.isDeletingReport) return;
    this.deleteTargetReport = null;
    this.deleteReportError = '';
  }

  confirmDeleteReport(): void {
    if (!this.deleteTargetReport) return;
    this.isDeletingReport = true;
    this.deleteReportError = '';
    const reportId = this.deleteTargetReport.id;

    this.projectService.deleteReport(reportId).subscribe({
      next: () => {
        this.isDeletingReport = false;
        this.deleteTargetReport = null;
        if (this.historyReports.length > 0) {
          this.historyReports = this.historyReports.filter(r => r.id !== reportId);
        }
        this.loadProjects();
        this.loadPaginatedReports();
        this.loadWorkspaceSummaryStats();
      },
      error: (err) => {
        this.isDeletingReport = false;
        this.deleteReportError = err?.error?.detail || err?.error?.message || 'Failed to delete report.';
      }
    });
  }

  deleteHistoryReport(reportId: number): void {
    this.openDeleteReportModal(reportId, this.historyProject?.name);
  }

  deleteReport(reportId: number): void {
    this.openDeleteReportModal(reportId);
  }

  canProject(project: Project, perm: string): boolean {
    return this.projectService.hasProjectPermission(project, perm);
  }

  openTeamModal(project: Project): void {
    this.teamProject = project;
    this.teamMembers = [];
    this.teamError = '';
    this.editingMember = null;
    this.teamSelectedUser = null;
    this.teamUserQuery = '';
    this.isLoadingTeam = true;
    this.projectService.getProjectMembers(project.id).subscribe({
      next: (members) => {
        this.isLoadingTeam = false;
        this.teamMembers = members || [];
      },
      error: (err) => {
        this.isLoadingTeam = false;
        this.teamError = err?.error?.detail || 'Failed to load project members.';
      }
    });
  }

  closeTeamModal(): void {
    this.teamProject = null;
    this.editingMember = null;
  }

  searchTeamUsers(): void {
    this.authService.searchUsers(this.teamUserQuery).subscribe({
      next: (users) => {
        const existingIds = new Set(this.teamMembers.map(m => m.user_id));
        this.teamSearchResults = (users || []).filter(u => !existingIds.has(u.id));
      },
      error: () => {
        this.teamSearchResults = [];
      }
    });
  }

  pickTeamUser(u: User): void {
    this.teamSelectedUser = u;
    this.teamUserQuery = `${u.username} (${u.email})`;
    this.teamSearchResults = [];
  }

  toggleTeamInvitePerm(key: string): void {
    this.teamCustomPerms = this.teamCustomPerms.includes(key)
      ? this.teamCustomPerms.filter(k => k !== key)
      : [...this.teamCustomPerms, key];
  }

  inviteToTeam(): void {
    if (!this.teamProject || !this.teamSelectedUser) return;
    this.teamError = '';
    this.projectService.inviteProjectMember(this.teamProject.id, {
      user_id: this.teamSelectedUser.id,
      project_role: this.teamInviteRole,
      permissions: this.teamInviteRole === 'custom' ? this.teamCustomPerms : undefined
    }).subscribe({
      next: (added) => {
        this.teamMembers.push(added);
        this.teamSelectedUser = null;
        this.teamUserQuery = '';
        this.notificationService.notifySuccess('Member Invited', `${added.username} added as ${added.project_role}.`, 'system');
      },
      error: (err) => {
        this.teamError = err?.error?.detail || 'Failed to invite member.';
      }
    });
  }

  startEditMember(m: ProjectMember): void {
    this.editingMember = m;
    this.editMemberRole = m.project_role;
    this.editMemberPerms = [...(m.permissions || [])];
  }

  toggleEditMemberPerm(key: string): void {
    this.editMemberPerms = this.editMemberPerms.includes(key)
      ? this.editMemberPerms.filter(k => k !== key)
      : [...this.editMemberPerms, key];
  }

  saveMemberPermissions(): void {
    if (!this.teamProject || !this.editingMember) return;
    this.projectService.updateProjectMember(this.teamProject.id, this.editingMember.user_id, {
      project_role: this.editMemberRole,
      permissions: this.editMemberRole === 'custom' ? this.editMemberPerms : undefined
    }).subscribe({
      next: (updated) => {
        this.teamMembers = this.teamMembers.map(m => m.user_id === updated.user_id ? updated : m);
        this.editingMember = null;
        this.notificationService.notifySuccess('Permissions Updated', `${updated.username} is now ${updated.project_role}.`, 'system');
      },
      error: (err) => {
        this.teamError = err?.error?.detail || 'Failed to update member.';
      }
    });
  }

  removeTeamMember(m: ProjectMember): void {
    if (!this.teamProject) return;
    this.projectService.removeProjectMember(this.teamProject.id, m.user_id).subscribe({
      next: () => {
        this.teamMembers = this.teamMembers.filter(x => x.user_id !== m.user_id);
      },
      error: (err) => {
        this.teamError = err?.error?.detail || 'Failed to remove member.';
      }
    });
  }
}
