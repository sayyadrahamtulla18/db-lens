import { Component, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { Router } from '@angular/router';
import { ProjectService } from '../../core/services/project.service';
import { AuthService } from '../../core/services/auth.service';
import { NotificationService } from '../../core/services/notification.service';
import { ConnectionTesterComponent } from '../../shared/components/connection-tester/connection-tester.component';
import { DatabaseConnection } from '../../core/models/schema.models';
import {
  PROJECT_PERMISSION_OPTIONS,
  PROJECT_ROLE_OPTIONS,
  ProjectMemberInvite,
  User
} from '../../core/models/auth.models';
import { SanitizeInputDirective } from '../../core/directives/sanitize-input.directive';

@Component({
  selector: 'app-wizard',
  standalone: true,
  imports: [CommonModule, FormsModule, ConnectionTesterComponent, SanitizeInputDirective],
  templateUrl: './wizard.component.html',
  styleUrl: './wizard.component.css'
})
export class WizardComponent {
  private projectService = inject(ProjectService);
  private authService = inject(AuthService);
  private router = inject(Router);
  private notificationService = inject(NotificationService);

  readonly projectRoleOptions = PROJECT_ROLE_OPTIONS;
  readonly projectPermissionOptions = PROJECT_PERMISSION_OPTIONS;

  // Team & Access Control (Step 4)
  userSearchQuery = '';
  searchedUsers: User[] = [];
  selectedInviteUser: User | null = null;
  inviteRole = 'engineer';
  inviteCustomPermissions: string[] = ['diff_view', 'chat'];
  invitedMembers: ProjectMemberInvite[] = [];

  currentStep = 1;
  projectName = 'Heterogeneous Audit Pipeline';
  projectClient = 'Enterprise Clients';
  projectTagsInput = 'audit, production, uat';
  projectDescription = 'Multi-database comparison pipeline across MySQL, PostgreSQL, Oracle, and MSSQL.';

  activePairIndex = 0;
  dbPairs: { pair_name: string; source_config: DatabaseConnection; target_config: DatabaseConnection }[] = [
    {
      pair_name: 'Primary Pipeline (MySQL ➔ Oracle)',
      source_config: {
        type: 'MYSQL',
        host: '127.0.0.1',
        port: 3306,
        database: 'netraa_uat',
        username: 'root',
        password: ''
      },
      target_config: {
        type: 'ORACLE',
        host: '127.0.0.1',
        port: 1521,
        database: 'XEPDB1',
        username: 'NETRAA',
        password: ''
      }
    }
  ];

  selectedScope = 'STRUCTURE';
  isTestingDual = false;
  dualPingResult: { success: boolean; message: string } | null = null;
  isLaunching = false;

  get activePair() {
    return this.dbPairs[this.activePairIndex] || this.dbPairs[0];
  }

  addPair(): void {
    const nextIdx = this.dbPairs.length + 1;
    this.dbPairs.push({
      pair_name: `Pair #${nextIdx} (PostgreSQL ➔ MSSQL)`,
      source_config: {
        type: 'POSTGRESQL',
        host: '127.0.0.1',
        port: 5432,
        database: 'app_uat',
        username: 'postgres',
        password: ''
      },
      target_config: {
        type: 'SQL_SERVER',
        host: '127.0.0.1',
        port: 1433,
        database: 'app_prod',
        username: 'sa',
        password: ''
      }
    });
    this.activePairIndex = this.dbPairs.length - 1;
  }

  removePair(idx: number, event: MouseEvent): void {
    event.stopPropagation();
    if (this.dbPairs.length <= 1) return;
    this.dbPairs.splice(idx, 1);
    if (this.activePairIndex >= this.dbPairs.length) {
      this.activePairIndex = this.dbPairs.length - 1;
    }
  }

  selectActivePair(idx: number): void {
    this.activePairIndex = idx;
    this.dualPingResult = null;
  }

  goToStep(step: number): void {
    if (step <= this.currentStep + 1) {
      this.currentStep = step;
    }
  }

  nextStep(): void {
    if (this.currentStep < 5) {
      this.currentStep++;
    }
  }

  prevStep(): void {
    if (this.currentStep > 1) {
      this.currentStep--;
    }
  }

  onSourceTested(result: { success: boolean }): void {
    console.log('Source tested:', result);
  }

  onTargetTested(result: { success: boolean }): void {
    console.log('Target tested:', result);
  }

  runDualPing(): void {
    this.isTestingDual = true;
    this.dualPingResult = null;

    this.projectService.testDualConnection(this.activePair.source_config, this.activePair.target_config).subscribe({
      next: (res) => {
        this.isTestingDual = false;
        const srcOk = res.source?.success;
        const tgtOk = res.target?.success;
        if (srcOk && tgtOk) {
          this.dualPingResult = {
            success: true,
            message: `🟢 Pre-Flight Passed! Source ping: ${res.source.response_time_ms}ms, Target ping: ${res.target.response_time_ms}ms.`
          };
        } else {
          this.dualPingResult = {
            success: false,
            message: `🔴 Pre-Flight Warning: Source (${srcOk ? 'OK' : 'Failed'}), Target (${tgtOk ? 'OK' : 'Failed'}).`
          };
        }
      },
      error: (err) => {
        this.isTestingDual = false;
        this.dualPingResult = {
          success: false,
          message: err?.error?.detail || '🔴 Pre-Flight Connection Failed. Verify network reachability, host, and port.'
        };
      }
    });
  }

  launchComparison(): void {
    this.isLaunching = true;

    // Map UI scope labels → backend scan_type values expected by Python engine
    const scanTypeMap: Record<string, string> = {
      SCHEMA: 'schema',
      STRUCTURE: 'structure',
      FULL: 'full'
    };
    const scanType = scanTypeMap[this.selectedScope] || 'schema';

    const tags = this.projectTagsInput
      ? this.projectTagsInput.split(',').map(t => t.trim()).filter(Boolean)
      : [];

    // Save project with client, tags, description, DB pairs, and invited team members
    this.projectService.createProject({
      name: this.projectName,
      description: this.projectDescription,
      client: this.projectClient || undefined,
      tags: tags.length ? tags : undefined,
      db_pairs: this.dbPairs as any,
      source: this.activePair.source_config,
      target: this.activePair.target_config,
      members: this.invitedMembers
    }).subscribe({
      next: (savedProject) => {
        // Run comparison for the selected active pair
        this.projectService.runComparison({
          projectId: savedProject.id,
          name: `${this.projectName} (${this.activePair.pair_name || 'Scan'})`,
          sourceConfig: this.activePair.source_config,
          targetConfig: this.activePair.target_config,
          scanType
        }).subscribe({
          next: (res) => {
            this.isLaunching = false;
            const reportId = res.report_id || res.id || res.run_id || 1;
            this.notificationService.notifySuccess(
              'DB Diff Completed',
              `Audit comparison for "${this.projectName}" finished successfully.`,
              'diff',
              `/comparison/${reportId}`
            );
            this.router.navigate(['/comparison', reportId]);
          },
          error: (err) => {
            this.isLaunching = false;
            const msg = err?.error?.detail || err?.error?.message || 'Comparison audit execution failed. Check engine logs for details.';
            this.dualPingResult = {
              success: false,
              message: `🔴 ${msg}`
            };
            this.notificationService.notifyError('DB Diff Failed', `"${this.projectName}": ${msg}`, 'diff');
          }
        });
      },
      error: (err) => {
        this.isLaunching = false;
        this.dualPingResult = {
          success: false,
          message: err?.error?.detail || 'Failed to save project metadata.'
        };
      }
    });
  }

  onUserSearch(): void {
    this.authService.searchUsers(this.userSearchQuery).subscribe({
      next: (users) => {
        const myId = this.authService.currentUser()?.id;
        this.searchedUsers = (users || []).filter(u => u.id !== myId);
      },
      error: () => {
        this.searchedUsers = [];
      }
    });
  }

  selectInviteUser(u: User): void {
    this.selectedInviteUser = u;
    this.userSearchQuery = `${u.username} (${u.email})`;
    this.searchedUsers = [];
  }

  toggleInvitePermission(key: string): void {
    this.inviteCustomPermissions = this.inviteCustomPermissions.includes(key)
      ? this.inviteCustomPermissions.filter(k => k !== key)
      : [...this.inviteCustomPermissions, key];
  }

  addInvitedMember(): void {
    if (!this.selectedInviteUser) return;
    const u = this.selectedInviteUser;
    const existingIdx = this.invitedMembers.findIndex(m => m.user_id === u.id);
    const entry: ProjectMemberInvite = {
      user_id: u.id,
      username: u.username,
      email: u.email,
      project_role: this.inviteRole,
      permissions: this.inviteRole === 'custom' ? [...this.inviteCustomPermissions] : undefined
    };
    if (existingIdx >= 0) {
      this.invitedMembers[existingIdx] = entry;
    } else {
      this.invitedMembers.push(entry);
    }
    this.selectedInviteUser = null;
    this.userSearchQuery = '';
  }

  removeInvitedMember(userId?: number): void {
    this.invitedMembers = this.invitedMembers.filter(m => m.user_id !== userId);
  }
}

