import { Component, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { RouterModule, Router } from '@angular/router';
import { AuthService } from '../../../core/services/auth.service';
import { ThemeService } from '../../../core/services/theme.service';

@Component({
  selector: 'app-navbar',
  standalone: true,
  imports: [CommonModule, RouterModule],
  template: `
    <header class="topbar">
      <div class="topbar-left">
        <a routerLink="/dashboard" class="brand">
          <span class="brand-icon">⚡</span>
          <span class="brand-title">DB-Lens<span class="brand-sub">Suite</span></span>
          <span class="badge-version">v2.0</span>
        </a>
      </div>

      <div class="topbar-right">
        <!-- Theme Toggle Button -->
        <button 
          type="button" 
          class="btn-theme-toggle" 
          (click)="themeService.toggleTheme()" 
          [title]="themeService.isDark() ? 'Switch to Light Mode' : 'Switch to Dark Mode'"
        >
          <span class="theme-icon">{{ themeService.isDark() ? '☀️' : '🌙' }}</span>
          <span class="theme-label">{{ themeService.isDark() ? 'Light' : 'Dark' }}</span>
        </button>

        <div class="user-pill" *ngIf="user(); else guest">
          <div class="avatar">{{ user()?.username?.charAt(0)?.toUpperCase() || 'U' }}</div>
          <span class="username">{{ user()?.username }}</span>
          <button type="button" class="btn-logout" (click)="logout()" title="Logout">⏻</button>
        </div>

        <ng-template #guest>
          <a routerLink="/auth/login" class="btn btn-secondary btn-sm">Sign In</a>
        </ng-template>
      </div>
    </header>
  `,
  styles: [`
    :host {
      position: sticky;
      top: 0;
      z-index: 1000;
      display: block;
      width: 100%;
    }
    .topbar {
      height: 60px;
      background: color-mix(in srgb, var(--bg-card, #ffffff) 86%, transparent);
      backdrop-filter: blur(14px);
      -webkit-backdrop-filter: blur(14px);
      border-bottom: 1px solid var(--border-light, #e2e8f0);
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 0 clamp(0.75rem, 2vw, 2.5rem);
      position: sticky;
      top: 0;
      z-index: 100;
      transition: background-color 0.2s ease, border-color 0.2s ease;
    }
    .topbar-left {
      display: flex;
      align-items: center;
      gap: 12px;
    }
    .brand {
      display: flex;
      align-items: center;
      gap: 8px;
      text-decoration: none;
      color: inherit;
    }
    .brand-icon {
      font-size: 1.25rem;
      display: inline-block;
      transition: transform 0.3s cubic-bezier(0.16, 1, 0.3, 1);
    }
    .brand:hover .brand-icon {
      transform: scale(1.18) rotate(-8deg);
    }
    .brand-title {
      font-size: clamp(1rem, 1.2vw, 1.25rem);
      font-weight: 800;
      letter-spacing: -0.02em;
      color: var(--text-primary, #0f172a);
      white-space: nowrap;
    }
    .brand-sub {
      color: var(--primary, #2563eb);
      margin-left: 3px;
    }
    .badge-version {
      font-size: 0.65rem;
      background: var(--bg-muted, #f1f5f9);
      color: var(--text-muted, #64748b);
      padding: 2px 6px;
      border-radius: 4px;
      font-weight: 700;
    }
    .topbar-right {
      display: flex;
      align-items: center;
      gap: clamp(0.4rem, 1vw, 1rem);
    }
    .btn-theme-toggle {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 5px 10px;
      border-radius: 9999px;
      border: 1px solid var(--border-light, #e2e8f0);
      background: var(--bg-subtle, #f8fafc);
      color: var(--text-primary, #0f172a);
      font-size: 0.75rem;
      font-weight: 700;
      cursor: pointer;
      transition: all 0.2s ease;
      white-space: nowrap;
    }
    .btn-theme-toggle:hover {
      background: var(--bg-card-hover, #f1f5f9);
      border-color: var(--border-subtle, #cbd5e1);
      transform: translateY(-1px);
    }
    .theme-icon {
      font-size: 0.9rem;
      display: inline-block;
      transition: transform 0.35s cubic-bezier(0.16, 1, 0.3, 1);
    }
    .btn-theme-toggle:hover .theme-icon {
      transform: rotate(24deg) scale(1.15);
    }
    .theme-label { text-transform: uppercase; letter-spacing: 0.04em; }
    .user-pill {
      display: flex;
      align-items: center;
      gap: 8px;
      padding: 4px 10px 4px 6px;
      background: var(--bg-subtle, #f8fafc);
      border: 1px solid var(--border-light, #e2e8f0);
      border-radius: 9999px;
    }
    .avatar {
      width: 28px;
      height: 28px;
      border-radius: 50%;
      background: var(--primary, #2563eb);
      color: #ffffff;
      font-size: 0.8rem;
      font-weight: 700;
      display: flex;
      align-items: center;
      justify-content: center;
      flex-shrink: 0;
    }
    .username {
      font-size: 0.85rem;
      font-weight: 600;
      color: var(--text-primary, #0f172a);
      max-width: 100px;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
    .btn-logout {
      background: none;
      border: none;
      cursor: pointer;
      color: var(--text-muted, #94a3b8);
      font-size: 0.9rem;
      padding: 2px 4px;
      display: flex;
      align-items: center;
    }
    .btn-logout:hover { color: var(--danger, #ef4444); }
    .btn {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 0.45rem 0.9rem;
      border-radius: 8px;
      font-size: 0.85rem;
      font-weight: 600;
      text-decoration: none;
      cursor: pointer;
      border: none;
      transition: all 0.15s ease;
      white-space: nowrap;
    }
    .btn-primary {
      background: var(--primary, #2563eb);
      color: #ffffff;
    }
    .btn-primary:hover {
      background: var(--primary-hover, #1d4ed8);
    }
    .btn-admin {
      background: linear-gradient(135deg, rgba(168, 85, 247, 0.15), rgba(99, 102, 241, 0.15));
      border: 1px solid rgba(168, 85, 247, 0.4);
      color: #c084fc;
      font-weight: 700;
      text-decoration: none;
    }
    .btn-admin:hover {
      background: linear-gradient(135deg, rgba(168, 85, 247, 0.3), rgba(99, 102, 241, 0.3));
      border-color: rgba(168, 85, 247, 0.6);
      transform: translateY(-1px);
    }
    .btn-secondary {
      background: var(--bg-subtle, #f8fafc);
      color: var(--text-primary, #0f172a);
      border: 1px solid var(--border-light, #cbd5e1);
    }

    /* Responsive Breakpoints */
    @media (max-width: 640px) {
      .badge-version {
        display: none;
      }
      .btn .btn-text {
        display: none;
      }
      .btn-sm {
        padding: 0.45rem 0.65rem;
      }
      .theme-label {
        display: none;
      }
      .btn-theme-toggle {
        padding: 5px 8px;
      }
      .username {
        display: none;
      }
      .user-pill {
        padding: 2px 6px 2px 2px;
      }
    }
    @media (min-width: 2200px) {
      .topbar {
        height: 75px;
      }
      .brand-title {
        font-size: 1.5rem;
      }
      .btn {
        font-size: 1rem;
        padding: 0.6rem 1.25rem;
      }
      .btn-theme-toggle {
        font-size: 0.9rem;
        padding: 7px 14px;
      }
    }
  `]
})
export class NavbarComponent {
  private authService = inject(AuthService);
  private router = inject(Router);
  themeService = inject(ThemeService);

  user = this.authService.currentUser;

  logout(): void {
    this.authService.logout();
    this.router.navigate(['/auth/login']);
  }
}
