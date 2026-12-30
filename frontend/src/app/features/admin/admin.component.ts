import { Component, OnInit, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { RouterModule } from '@angular/router';
import { AdminService } from '../../core/services/admin.service';
import { AuthService } from '../../core/services/auth.service';
import { User, AdminStats, AdminCreateUserRequest, AdminProjectSummary, RBAC_PERMISSION_OPTIONS } from '../../core/models/auth.models';
import { SanitizeInputDirective } from '../../core/directives/sanitize-input.directive';

@Component({
  selector: 'app-admin',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterModule, SanitizeInputDirective],
  templateUrl: './admin.component.html',
  styleUrl: './admin.component.css'
})
export class AdminComponent implements OnInit {
  private adminService = inject(AdminService);
  private authService = inject(AuthService);

  users: User[] = [];
  filteredUsers: User[] = [];
  allProjects: AdminProjectSummary[] = [];
  stats: AdminStats | null = null;
  loading: boolean = false;
  submitting: boolean = false;
  readonly permissionOptions = RBAC_PERMISSION_OPTIONS;

  searchQuery: string = '';
  roleFilter: string = 'ALL';

  alertMessage: string = '';
  alertType: 'success' | 'error' = 'success';

  showCreateModal: boolean = false;
  newUser: AdminCreateUserRequest = {
    username: '',
    email: '',
    password: '',
    role: 'user'
  };

  editingUser: User | null = null;
  editUsername: string = '';
  editEmail: string = '';
  editRole: string = 'user';
  editCustomPermissions: string[] = [];
  editAllowedProjectIds: number[] = [];

  userToDelete: User | null = null;

  get currentUserId(): number | null {
    return this.authService.currentUser()?.id || null;
  }

  ngOnInit(): void {
    this.loadData();
  }

  loadData(): void {
    this.loading = true;
    this.adminService.getStats().subscribe({
      next: (s) => this.stats = s,
      error: (err) => console.error('Failed to fetch stats:', err)
    });

    this.adminService.getProjects().subscribe({
      next: (projs) => this.allProjects = projs || [],
      error: () => {}
    });

    this.adminService.getUsers().subscribe({
      next: (res) => {
        this.users = res;
        this.applyFilter();
        this.loading = false;
      },
      error: (err) => {
        console.error('Failed to load users:', err);
        this.showAlert(err?.error?.detail || 'Failed to load user directory.', 'error');
        this.loading = false;
      }
    });
  }

  applyFilter(): void {
    const q = this.searchQuery.toLowerCase().trim();
    this.filteredUsers = this.users.filter(u => {
      const matchesSearch = !q || 
        u.username.toLowerCase().includes(q) || 
        u.email.toLowerCase().includes(q);
      const matchesRole = this.roleFilter === 'ALL' || (u.role || 'user').toLowerCase() === this.roleFilter.toLowerCase();
      return matchesSearch && matchesRole;
    });
  }

  getAdminCount(): number {
    return this.users.filter(u => (u.role || 'user').toLowerCase() === 'admin').length;
  }

  getRoleClass(role?: string): string {
    const r = (role || 'user').toLowerCase();
    switch (r) {
      case 'admin': return 'role-admin';
      default: return 'role-user';
    }
  }

  onRoleChange(user: User, event: Event): void {
    const select = event.target as HTMLSelectElement;
    const newRole = select.value;
    if (newRole === user.role) return;

    this.adminService.updateUserRole(user.id, newRole).subscribe({
      next: (updated) => {
        user.role = updated.role;
        this.showAlert(`Updated role for ${user.username} to ${newRole.toUpperCase()}.`, 'success');
        this.loadData();
      },
      error: (err) => {
        select.value = user.role || 'user';
        this.showAlert(err?.error?.detail || 'Could not update user role.', 'error');
      }
    });
  }

  openCreateModal(): void {
    this.newUser = {
      username: '',
      email: '',
      password: '',
      role: 'user'
    };
    this.showCreateModal = true;
  }

  toggleNewPermission(key: string): void {
    const list = this.newUser.custom_permissions || [];
    this.newUser.custom_permissions = list.includes(key)
      ? list.filter(k => k !== key)
      : [...list, key];
  }

  toggleNewProject(id: number): void {
    const list = this.newUser.allowed_project_ids || [];
    this.newUser.allowed_project_ids = list.includes(id)
      ? list.filter(p => p !== id)
      : [...list, id];
  }

  openAccessModal(user: User): void {
    this.editingUser = user;
    this.editUsername = user.username;
    this.editEmail = user.email;
    this.editRole = user.role || 'user';
    this.editCustomPermissions = [...(user.custom_permissions || [])];
    this.editAllowedProjectIds = [...(user.allowed_project_ids || [])];
  }

  closeAccessModal(): void {
    this.editingUser = null;
  }

  toggleEditPermission(key: string): void {
    this.editCustomPermissions = this.editCustomPermissions.includes(key)
      ? this.editCustomPermissions.filter(k => k !== key)
      : [...this.editCustomPermissions, key];
  }

  toggleEditProject(id: number): void {
    this.editAllowedProjectIds = this.editAllowedProjectIds.includes(id)
      ? this.editAllowedProjectIds.filter(p => p !== id)
      : [...this.editAllowedProjectIds, id];
  }

  saveUserAccess(): void {
    if (!this.editingUser) return;
    const target = this.editingUser;
    const uname = this.editUsername.trim();
    const uemail = this.editEmail.trim();
    if (!uname || !uemail) {
      this.showAlert('Username and email are required.', 'error');
      return;
    }

    this.submitting = true;
    const identityChanged = uname !== target.username || uemail !== target.email;
    const roleChanged = this.editRole !== (target.role || 'user');

    const finishRoleUpdate = () => {
      if (!roleChanged) {
        this.submitting = false;
        this.editingUser = null;
        this.showAlert(`Updated user details for ${uname}.`, 'success');
        this.loadData();
        return;
      }
      this.adminService.updateUserRole(target.id, this.editRole).subscribe({
        next: () => {
          this.submitting = false;
          this.editingUser = null;
          this.showAlert(`Updated user details and role for ${uname}.`, 'success');
          this.loadData();
        },
        error: (err) => {
          this.submitting = false;
          this.showAlert(err?.error?.detail || 'Failed to update user role.', 'error');
        }
      });
    };

    if (identityChanged) {
      this.adminService.updateUserIdentity(target.id, uname, uemail).subscribe({
        next: () => finishRoleUpdate(),
        error: (err) => {
          this.submitting = false;
          this.showAlert(err?.error?.detail || 'Failed to update username or email.', 'error');
        }
      });
    } else {
      finishRoleUpdate();
    }
  }

  closeCreateModal(): void {
    this.showCreateModal = false;
  }

  submitCreateUser(): void {
    if (!this.newUser.username || !this.newUser.email || !this.newUser.password) return;
    this.submitting = true;

    this.adminService.createUser(this.newUser).subscribe({
      next: (created) => {
        this.submitting = false;
        this.closeCreateModal();
        this.showAlert(`Successfully provisioned account for ${created.username} (${created.role}).`, 'success');
        this.loadData();
      },
      error: (err) => {
        this.submitting = false;
        this.showAlert(err?.error?.detail || 'Account provisioning failed.', 'error');
      }
    });
  }

  promptDeleteUser(user: User): void {
    this.userToDelete = user;
  }

  cancelDeleteUser(): void {
    this.userToDelete = null;
  }

  confirmDeleteUser(): void {
    if (!this.userToDelete) return;
    const target = this.userToDelete;
    this.submitting = true;

    this.adminService.deleteUser(target.id).subscribe({
      next: () => {
        this.submitting = false;
        this.userToDelete = null;
        this.showAlert(`User '${target.username}' was successfully removed.`, 'success');
        this.loadData();
      },
      error: (err) => {
        this.submitting = false;
        this.showAlert(err?.error?.detail || 'Failed to delete user.', 'error');
      }
    });
  }

  private showAlert(msg: string, type: 'success' | 'error'): void {
    this.alertMessage = msg;
    this.alertType = type;
    setTimeout(() => {
      if (this.alertMessage === msg) {
        this.alertMessage = '';
      }
    }, 5000);
  }
}
