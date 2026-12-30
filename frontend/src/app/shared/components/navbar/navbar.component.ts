import { Component, ElementRef, HostListener, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { RouterModule, Router } from '@angular/router';
import { AuthService } from '../../../core/services/auth.service';
import { ThemeService } from '../../../core/services/theme.service';
import { NotificationService, AppNotification } from '../../../core/services/notification.service';
import { ChatService } from '../../../core/services/chat.service';
import { resolveEngineAssetUrl } from '../../../core/config/api-endpoints';

@Component({
  selector: 'app-navbar',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterModule],
  template: `
    <header class="topbar">
      <div class="topbar-left">
        <a routerLink="/dashboard" class="brand">
          <span class="brand-icon">⚡</span>
          <span class="brand-title">DB-Lens<span class="brand-sub">Suite</span></span>
          <span class="badge-version">v2.0</span>
        </a>
      </div>

      <!-- Centered Animated Creator Tribute -->
      <div class="topbar-center" title="Imagined, Designed &amp; Developed by Sayyad">
        <div class="creator-tribute">
          <span class="creator-sheen" aria-hidden="true"></span>
          <span class="creator-emblem" aria-hidden="true">
            <svg width="28" height="28" viewBox="0 0 32 32" fill="none">
              <defs>
                <linearGradient id="sayyadGrad" x1="0" y1="0" x2="32" y2="32" gradientUnits="userSpaceOnUse">
                  <stop offset="0%" stop-color="#38bdf8"/>
                  <stop offset="50%" stop-color="#8b5cf6"/>
                  <stop offset="100%" stop-color="#10b981"/>
                </linearGradient>
                <radialGradient id="sayyadGlow" cx="50%" cy="50%" r="50%">
                  <stop offset="0%" stop-color="#8b5cf6" stop-opacity="0.45"/>
                  <stop offset="100%" stop-color="#38bdf8" stop-opacity="0"/>
                </radialGradient>
              </defs>
              <circle cx="16" cy="16" r="14" fill="url(#sayyadGlow)"/>
              <g class="orb-ring-outer">
                <circle cx="16" cy="16" r="13" stroke="url(#sayyadGrad)" stroke-width="1.4" stroke-dasharray="10 5 3 5" stroke-linecap="round"/>
                <circle cx="16" cy="3" r="1.6" fill="#38bdf8"/>
                <circle cx="29" cy="16" r="1.5" fill="#10b981"/>
              </g>
              <g class="orb-ring-inner">
                <polygon points="16,6 24.5,11 24.5,21 16,26 7.5,21 7.5,11" stroke="url(#sayyadGrad)" stroke-width="1.1" stroke-opacity="0.65" fill="none"/>
              </g>
              <path class="orb-spark" d="M16 9.2L17.9 14.1L22.8 16L17.9 17.9L16 22.8L14.1 17.9L9.2 16L14.1 14.1Z" fill="url(#sayyadGrad)"/>
            </svg>
          </span>
          <span class="creator-text">
            <span class="creator-prefix">Imagined, Architected &amp; Crafted by</span>
            <strong class="creator-name">Sayyad</strong>
          </span>
          <span class="creator-waves" aria-hidden="true">
            <span class="wave-bar"></span>
            <span class="wave-bar"></span>
            <span class="wave-bar"></span>
          </span>
        </div>
      </div>

      <div class="topbar-right">
        <!-- Team & Direct Chat Toggle -->
        <button
          *ngIf="user()"
          type="button"
          class="btn-notif"
          (click)="chatService.toggleDrawer()"
          title="Team & Direct Chat"
          aria-label="Team & Direct Chat"
        >
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"></path>
          </svg>
          <span class="notif-badge" *ngIf="chatService.totalUnread() > 0">
            {{ chatService.totalUnread() > 99 ? '99+' : chatService.totalUnread() }}
          </span>
        </button>

        <!-- Project Join Invites Icon -->
        <div class="notif-wrapper" *ngIf="user()">
          <button
            type="button"
            class="btn-notif"
            (click)="toggleInvites($event)"
            [title]="'Project Join Requests'"
            aria-label="Project Join Requests"
          >
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <path d="M16 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"></path>
              <circle cx="8.5" cy="7" r="4"></circle>
              <line x1="20" y1="8" x2="20" y2="14"></line>
              <line x1="23" y1="11" x2="17" y2="11"></line>
            </svg>
            <span class="notif-badge" style="background: #6366f1;" *ngIf="notificationService.unreadInvitesCount() > 0">
              {{ notificationService.unreadInvitesCount() > 99 ? '99+' : notificationService.unreadInvitesCount() }}
            </span>
          </button>

          <div class="notif-dropdown" *ngIf="invitesOpen" (click)="$event.stopPropagation()">
            <div class="notif-head">
              <span class="notif-title">Project Join Requests</span>
              <button
                type="button"
                class="notif-action-btn"
                *ngIf="notificationService.unreadInvitesCount() > 0"
                (click)="notificationService.markAllAsRead('project_invite')"
              >
                Mark all read
              </button>
            </div>

            <div class="notif-list" *ngIf="notificationService.projectInvites().length > 0; else emptyInvites">
              <div
                class="notif-item"
                *ngFor="let inv of notificationService.projectInvites(); trackBy: trackByNotifId"
                [class.unread]="!inv.read || inv.status === 'pending'"
              >
                <div class="notif-body">
                  <div class="notif-item-title">{{ inv.title }}</div>
                  <div class="notif-item-msg">{{ inv.message }}</div>
                  <div class="invite-actions" *ngIf="inv.status === 'pending'; else inviteStatusBadge">
                    <button type="button" class="btn-inv-accept" (click)="acceptInvite(inv)">Accept</button>
                    <button type="button" class="btn-inv-decline" (click)="declineInvite(inv)">Decline</button>
                  </div>
                  <ng-template #inviteStatusBadge>
                    <span class="invite-status-pill" [class.accepted]="inv.status === 'accepted'">
                      {{ (inv.status || 'accepted') | uppercase }}
                    </span>
                  </ng-template>
                </div>
                <button
                  type="button"
                  class="btn-notif-remove"
                  (click)="removeNotif($event, inv.id)"
                  title="Remove notification"
                  aria-label="Remove notification"
                >
                  ✕
                </button>
              </div>
            </div>

            <ng-template #emptyInvites>
              <div class="notif-empty">No project join invitations yet.</div>
            </ng-template>
          </div>
        </div>

        <!-- Notifications Bell -->
        <div class="notif-wrapper" *ngIf="user()">
          <button
            type="button"
            class="btn-notif"
            (click)="toggleNotifications($event)"
            [title]="'Notifications'"
            aria-label="Notifications"
          >
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"></path>
              <path d="M13.73 21a2 2 0 0 1-3.46 0"></path>
            </svg>
            <span class="notif-badge" *ngIf="notificationService.unreadCount() > 0">
              {{ notificationService.unreadCount() > 99 ? '99+' : notificationService.unreadCount() }}
            </span>
          </button>

          <div class="notif-dropdown" *ngIf="notifOpen" (click)="$event.stopPropagation()">
            <div class="notif-head">
              <span class="notif-title">Notifications</span>
              <div class="notif-actions">
                <button
                  type="button"
                  class="notif-action-btn"
                  *ngIf="notificationService.unreadCount() > 0"
                  (click)="notificationService.markAllAsRead('project_event')"
                >
                  Mark all read
                </button>
                <button
                  type="button"
                  class="notif-action-btn"
                  *ngIf="notificationService.eventNotifications().length > 0"
                  (click)="notificationService.clearAll()"
                >
                  Clear
                </button>
              </div>
            </div>

            <div class="notif-list" *ngIf="notificationService.eventNotifications().length > 0; else emptyNotifs">
              <div
                class="notif-item"
                *ngFor="let n of notificationService.eventNotifications(); trackBy: trackByNotifId"
                [class.unread]="!n.read"
                [class.notif-success]="n.type === 'success'"
                [class.notif-error]="n.type === 'error'"
                (click)="onNotificationClick(n)"
              >
                <div class="notif-dot-col">
                  <span class="notif-status-icon">{{ n.type === 'success' ? '✅' : (n.type === 'error' ? '❌' : 'ℹ️') }}</span>
                </div>
                <div class="notif-body">
                  <div class="notif-item-title">
                    {{ n.title }}
                    <span class="event-status-tag" *ngIf="n.status">{{ n.status | uppercase }}</span>
                  </div>
                  <div class="notif-item-msg">{{ n.message }}</div>
                  <div class="notif-progress-wrap" *ngIf="n.progress !== undefined">
                    <div class="notif-progress-bar">
                      <div
                        class="notif-progress-fill"
                        [class.fill-ok]="n.status === 'completed'"
                        [class.fill-err]="n.status === 'failed'"
                        [style.width.%]="n.progress"
                      ></div>
                    </div>
                    <span class="notif-progress-meta">
                      {{ n.progress }}%<ng-container *ngIf="n.durationMs !== undefined && n.durationMs !== null"> · {{ formatDuration(n.durationMs) }}</ng-container>
                    </span>
                  </div>
                  <div class="notif-item-time">{{ formatTime(n.timestamp) }}</div>
                </div>
                <span class="unread-dot" *ngIf="!n.read"></span>
                <button
                  type="button"
                  class="btn-notif-remove"
                  (click)="removeNotif($event, n.id)"
                  title="Remove notification"
                  aria-label="Remove notification"
                >
                  ✕
                </button>
              </div>
            </div>

            <ng-template #emptyNotifs>
              <div class="notif-empty">
                No notifications yet. Completed or failed diffs, dumps, imports, and migrations will appear here.
              </div>
            </ng-template>
          </div>
        </div>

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
          <button type="button" class="user-profile-trigger" (click)="openProfileModal()" title="Profile & Display Picture">
            <img *ngIf="avatarSrc()" [src]="avatarSrc()" class="avatar-img" alt="" />
            <div *ngIf="!avatarSrc()" class="avatar">{{ (user()?.display_name || user()?.username)?.charAt(0)?.toUpperCase() || 'U' }}</div>
            <span class="username">{{ user()?.display_name || user()?.username }}</span>
          </button>
          <button type="button" class="btn-logout" (click)="logout()" title="Logout" aria-label="Logout">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
              <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"></path>
              <polyline points="16 17 21 12 16 7"></polyline>
              <line x1="21" y1="12" x2="9" y2="12"></line>
            </svg>
          </button>
        </div>

        <ng-template #guest>
          <a routerLink="/auth/login" class="btn btn-secondary btn-sm">Sign In</a>
        </ng-template>
      </div>
    </header>

    <!-- User Profile & Display Picture (DP) Modal -->
    <div class="profile-backdrop" *ngIf="profileModalOpen" (click)="closeProfileModal()">
      <div class="profile-modal" (click)="$event.stopPropagation()">
        <div class="profile-modal-head">
          <h3>👤 Profile &amp; Display Picture</h3>
          <button type="button" class="btn-close-prof" (click)="closeProfileModal()">✕</button>
        </div>
        <div class="profile-modal-body">
          <div class="dp-preview-row">
            <img *ngIf="avatarSrc()" [src]="avatarSrc()" class="dp-large-img" alt="" />
            <div *ngIf="!avatarSrc()" class="dp-large-fallback">
              {{ (user()?.display_name || user()?.username)?.charAt(0)?.toUpperCase() || 'U' }}
            </div>
            <div class="dp-actions">
              <label class="btn btn-primary btn-sm">
                📷 Upload DP
                <input type="file" accept="image/png,image/jpeg,image/webp,image/gif" hidden (change)="onAvatarSelected($event)" />
              </label>
              <button type="button" class="btn btn-secondary btn-sm" *ngIf="avatarSrc()" (click)="removeAvatar()">
                Remove DP
              </button>
              <span class="dp-hint">PNG, JPG, WEBP or GIF (max 5 MB)</span>
            </div>
          </div>

          <div class="prof-field">
            <label>Username</label>
            <input type="text" [(ngModel)]="editUsername" placeholder="Enter username" class="prof-input" minlength="3" maxlength="50" />
          </div>

          <div class="prof-field">
            <label>Email Address</label>
            <input type="email" [(ngModel)]="editEmail" placeholder="Enter email address" class="prof-input" maxlength="255" />
          </div>

          <div class="prof-field">
            <label>Display Name</label>
            <input type="text" [(ngModel)]="editDisplayName" placeholder="Enter display name" class="prof-input" />
          </div>

          <div class="prof-error" *ngIf="profileError">{{ profileError }}</div>
        </div>
        <div class="profile-modal-foot">
          <button type="button" class="btn btn-secondary btn-sm" (click)="closeProfileModal()">Cancel</button>
          <button type="button" class="btn btn-primary btn-sm" (click)="saveProfile()" [disabled]="savingProfile">
            {{ savingProfile ? 'Saving...' : 'Save Profile' }}
          </button>
        </div>
      </div>
    </div>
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
    .topbar-center {
      display: flex;
      align-items: center;
      justify-content: center;
      flex: 1;
      padding: 0 1rem;
      min-width: 0;
    }
    .creator-tribute {
      position: relative;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 12px;
      min-width: clamp(320px, 32vw, 480px);
      padding: 7px 24px 7px 14px;
      border-radius: 9999px;
      background: linear-gradient(125deg, rgba(56, 189, 248, 0.1), rgba(139, 92, 246, 0.12), rgba(16, 185, 129, 0.1));
      border: 1px solid rgba(139, 92, 246, 0.38);
      box-shadow: 0 4px 20px -4px rgba(79, 70, 229, 0.25), inset 0 1px 0 rgba(255, 255, 255, 0.25);
      transition: transform 0.3s cubic-bezier(0.16, 1, 0.3, 1), box-shadow 0.3s ease, border-color 0.3s ease;
      cursor: default;
      white-space: nowrap;
      overflow: hidden;
    }
    .creator-tribute:hover {
      transform: translateY(-1px) scale(1.03);
      border-color: rgba(56, 189, 248, 0.7);
      box-shadow: 0 10px 28px -4px rgba(99, 102, 241, 0.42), 0 0 18px rgba(56, 189, 248, 0.2);
    }
    .creator-sheen {
      position: absolute;
      top: 0;
      left: -80%;
      width: 55%;
      height: 100%;
      background: linear-gradient(90deg, transparent, rgba(255, 255, 255, 0.32), transparent);
      transform: skewX(-22deg);
      animation: sayyadSheen 4.8s ease-in-out infinite;
      pointer-events: none;
    }
    .creator-emblem {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      flex-shrink: 0;
    }
    .orb-ring-outer {
      transform-origin: 16px 16px;
      animation: sayyadSpin 7s linear infinite;
    }
    .orb-ring-inner {
      transform-origin: 16px 16px;
      animation: sayyadSpinReverse 11s linear infinite;
    }
    .orb-spark {
      transform-origin: 16px 16px;
      animation: sayyadPulse 2.2s ease-in-out infinite;
    }
    .creator-text {
      display: inline-flex;
      align-items: baseline;
      gap: 6px;
      font-size: 0.84rem;
      font-weight: 600;
      color: var(--text-muted, #64748b);
      letter-spacing: 0.015em;
    }
    .creator-name {
      font-size: 0.96rem;
      font-weight: 900;
      letter-spacing: 0.03em;
      background: linear-gradient(90deg, #38bdf8, #8b5cf6, #ec4899, #10b981, #38bdf8);
      background-size: 250% auto;
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
      filter: drop-shadow(0 0 8px rgba(139, 92, 246, 0.25));
      animation: sayyadShimmer 3.8s linear infinite;
    }
    .creator-waves {
      display: inline-flex;
      align-items: center;
      gap: 2.5px;
      height: 14px;
      margin-left: 2px;
    }
    .wave-bar {
      width: 2.5px;
      height: 6px;
      border-radius: 999px;
      background: linear-gradient(180deg, #38bdf8, #8b5cf6);
      animation: sayyadWave 1.2s ease-in-out infinite;
    }
    .wave-bar:nth-child(2) {
      animation-delay: 0.2s;
      height: 11px;
      background: linear-gradient(180deg, #8b5cf6, #ec4899);
    }
    .wave-bar:nth-child(3) {
      animation-delay: 0.4s;
      height: 8px;
      background: linear-gradient(180deg, #10b981, #38bdf8);
    }
    @keyframes sayyadSpin {
      from { transform: rotate(0deg); }
      to { transform: rotate(360deg); }
    }
    @keyframes sayyadSpinReverse {
      from { transform: rotate(360deg); }
      to { transform: rotate(0deg); }
    }
    @keyframes sayyadPulse {
      0%, 100% { transform: scale(0.88); opacity: 0.85; }
      50% { transform: scale(1.16); opacity: 1; }
    }
    @keyframes sayyadShimmer {
      0% { background-position: 0% center; }
      100% { background-position: 250% center; }
    }
    @keyframes sayyadSheen {
      0%, 55% { left: -80%; }
      100% { left: 140%; }
    }
    @keyframes sayyadWave {
      0%, 100% { transform: scaleY(0.5); opacity: 0.65; }
      50% { transform: scaleY(1.25); opacity: 1; }
    }
    @media (max-width: 960px) {
      .topbar-center {
        display: none;
      }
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
    .notif-wrapper {
      position: relative;
    }
    .btn-notif {
      position: relative;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      width: 36px;
      height: 36px;
      border-radius: 9999px;
      border: 1px solid var(--border-light, #e2e8f0);
      background: var(--bg-subtle, #f8fafc);
      color: var(--text-primary, #0f172a);
      cursor: pointer;
      transition: all 0.2s ease;
    }
    .btn-notif:hover {
      background: var(--bg-card-hover, #f1f5f9);
      border-color: var(--border-subtle, #cbd5e1);
      transform: translateY(-1px);
    }
    .notif-badge {
      position: absolute;
      top: -4px;
      right: -4px;
      min-width: 18px;
      height: 18px;
      padding: 0 5px;
      border-radius: 9999px;
      background: #ef4444;
      color: #ffffff;
      font-size: 0.65rem;
      font-weight: 800;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      border: 2px solid var(--bg-card, #ffffff);
      line-height: 1;
    }
    .notif-dropdown {
      position: absolute;
      top: calc(100% + 10px);
      right: 0;
      width: 360px;
      max-width: calc(100vw - 24px);
      background: var(--bg-card, #ffffff);
      border: 1px solid var(--border-light, #e2e8f0);
      border-radius: 14px;
      box-shadow: 0 18px 40px rgba(15, 23, 42, 0.18);
      z-index: 1200;
      overflow: hidden;
    }
    .notif-head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 0.75rem 1rem;
      border-bottom: 1px solid var(--border-light, #e2e8f0);
    }
    .notif-title {
      font-size: 0.88rem;
      font-weight: 800;
      color: var(--text-primary, #0f172a);
    }
    .notif-actions {
      display: flex;
      gap: 0.6rem;
    }
    .notif-action-btn {
      border: none;
      background: transparent;
      color: var(--primary, #2563eb);
      font-size: 0.75rem;
      font-weight: 600;
      cursor: pointer;
      padding: 2px 4px;
    }
    .notif-action-btn:hover {
      text-decoration: underline;
    }
    .notif-list {
      max-height: 360px;
      overflow-y: auto;
    }
    .notif-item {
      display: flex;
      align-items: flex-start;
      gap: 0.65rem;
      padding: 0.75rem 1rem;
      border-bottom: 1px solid var(--border-light, #e2e8f0);
      cursor: pointer;
      transition: background-color 0.15s ease;
    }
    .notif-item:last-child {
      border-bottom: none;
    }
    .notif-item:hover {
      background: var(--bg-card-hover, rgba(148, 163, 184, 0.08));
    }
    .notif-item.unread {
      background: rgba(37, 99, 235, 0.06);
    }
    .notif-status-icon {
      font-size: 0.95rem;
      line-height: 1.2;
    }
    .notif-body {
      flex: 1;
      min-width: 0;
    }
    .notif-item-title {
      font-size: 0.82rem;
      font-weight: 700;
      color: var(--text-primary, #0f172a);
      margin-bottom: 2px;
    }
    .notif-item-msg {
      font-size: 0.78rem;
      color: var(--text-muted, #64748b);
      line-height: 1.35;
      word-break: break-word;
    }
    .notif-item-time {
      font-size: 0.7rem;
      color: var(--text-muted, #94a3b8);
      margin-top: 4px;
    }
    .unread-dot {
      width: 8px;
      height: 8px;
      border-radius: 50%;
      background: #2563eb;
      margin-top: 5px;
      flex-shrink: 0;
    }
    .btn-notif-remove {
      border: none;
      background: transparent;
      color: var(--text-muted, #94a3b8);
      font-size: 0.78rem;
      font-weight: 700;
      padding: 2px 5px;
      border-radius: 6px;
      cursor: pointer;
      flex-shrink: 0;
      line-height: 1;
    }
    .btn-notif-remove:hover {
      color: #ef4444;
      background: rgba(239, 68, 68, 0.12);
    }
    .notif-empty {
      padding: 1.5rem 1rem;
      text-align: center;
      font-size: 0.8rem;
      color: var(--text-muted, #64748b);
      line-height: 1.45;
    }
    .invite-actions {
      display: flex;
      gap: 6px;
      margin-top: 6px;
    }
    .btn-inv-accept, .btn-inv-decline {
      border: none;
      border-radius: 6px;
      padding: 3px 10px;
      font-size: 0.74rem;
      font-weight: 700;
      cursor: pointer;
    }
    .btn-inv-accept { background: #10b981; color: #fff; }
    .btn-inv-decline { background: rgba(239, 68, 68, 0.14); color: #ef4444; }
    .invite-status-pill, .event-status-tag {
      display: inline-block;
      margin-left: 6px;
      padding: 1px 6px;
      border-radius: 999px;
      font-size: 0.65rem;
      font-weight: 800;
      background: rgba(99, 102, 241, 0.14);
      color: #4f46e5;
    }
    .invite-status-pill.accepted {
      background: rgba(16, 185, 129, 0.14);
      color: #059669;
    }
    .notif-progress-wrap {
      display: flex;
      align-items: center;
      gap: 8px;
      margin-top: 6px;
    }
    .notif-progress-bar {
      flex: 1;
      height: 6px;
      border-radius: 999px;
      background: rgba(148, 163, 184, 0.25);
      overflow: hidden;
    }
    .notif-progress-fill {
      height: 100%;
      border-radius: 999px;
      background: linear-gradient(90deg, #3b82f6, #6366f1);
      transition: width 0.3s ease;
    }
    .notif-progress-fill.fill-ok {
      background: linear-gradient(90deg, #10b981, #059669);
    }
    .notif-progress-fill.fill-err {
      background: #ef4444;
    }
    .notif-progress-meta {
      font-size: 0.7rem;
      font-weight: 700;
      color: var(--text-muted, #64748b);
      white-space: nowrap;
    }
    .user-pill {
      display: flex;
      align-items: center;
      gap: 8px;
      padding: 4px 10px 4px 6px;
      background: var(--bg-subtle, #f8fafc);
      border: 1px solid var(--border-light, #e2e8f0);
      border-radius: 9999px;
    }
    .user-profile-trigger {
      display: flex;
      align-items: center;
      gap: 8px;
      background: transparent;
      border: none;
      padding: 0;
      cursor: pointer;
      color: inherit;
    }
    .avatar-img {
      width: 28px;
      height: 28px;
      border-radius: 50%;
      object-fit: cover;
      flex-shrink: 0;
    }
    .profile-backdrop {
      position: fixed;
      inset: 0;
      background: rgba(15, 23, 42, 0.45);
      z-index: 1600;
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 1rem;
    }
    .profile-modal {
      width: 420px;
      max-width: 100%;
      background: var(--bg-card, #ffffff);
      color: var(--text-primary, #0f172a);
      border-radius: 14px;
      border: 1px solid var(--border-light, #e2e8f0);
      box-shadow: 0 20px 45px rgba(15, 23, 42, 0.25);
      overflow: hidden;
    }
    .profile-modal-head {
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding: 0.9rem 1.15rem;
      border-bottom: 1px solid var(--border-light, #e2e8f0);
    }
    .profile-modal-head h3 { margin: 0; font-size: 1rem; }
    .btn-close-prof {
      border: none;
      background: transparent;
      color: inherit;
      font-size: 1rem;
      cursor: pointer;
    }
    .profile-modal-body {
      padding: 1.15rem;
      display: flex;
      flex-direction: column;
      gap: 1rem;
    }
    .dp-preview-row {
      display: flex;
      align-items: center;
      gap: 1rem;
    }
    .dp-large-img, .dp-large-fallback {
      width: 68px;
      height: 68px;
      border-radius: 50%;
      object-fit: cover;
      flex-shrink: 0;
    }
    .dp-large-fallback {
      background: #2563eb;
      color: #fff;
      display: flex;
      align-items: center;
      justify-content: center;
      font-size: 1.5rem;
      font-weight: 800;
    }
    .dp-actions {
      display: flex;
      flex-wrap: wrap;
      gap: 0.5rem;
      align-items: center;
    }
    .dp-hint {
      width: 100%;
      font-size: 0.74rem;
      color: var(--text-muted, #64748b);
    }
    .prof-field {
      display: flex;
      flex-direction: column;
      gap: 0.35rem;
    }
    .prof-field label { font-size: 0.8rem; font-weight: 600; }
    .prof-input {
      padding: 0.55rem 0.75rem;
      border-radius: 8px;
      border: 1px solid var(--border-light, #cbd5e1);
      background: var(--bg-subtle, #f8fafc);
      color: inherit;
      font-size: 0.88rem;
    }
    .prof-error {
      font-size: 0.8rem;
      color: #ef4444;
      font-weight: 600;
    }
    .profile-modal-foot {
      display: flex;
      justify-content: flex-end;
      gap: 0.6rem;
      padding: 0.85rem 1.15rem;
      border-top: 1px solid var(--border-light, #e2e8f0);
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
  private elementRef = inject(ElementRef);
  themeService = inject(ThemeService);
  notificationService = inject(NotificationService);
  chatService = inject(ChatService);

  user = this.authService.currentUser;
  notifOpen = false;
  invitesOpen = false;
  profileModalOpen = false;
  editUsername = '';
  editEmail = '';
  editDisplayName = '';
  savingProfile = false;
  profileError = '';

  avatarSrc(): string | null {
    return resolveEngineAssetUrl(this.user()?.avatar_url);
  }

  openProfileModal(): void {
    const u = this.user();
    this.editUsername = u?.username || '';
    this.editEmail = u?.email || '';
    this.editDisplayName = u?.display_name || u?.username || '';
    this.profileError = '';
    this.profileModalOpen = true;
  }

  closeProfileModal(): void {
    this.profileModalOpen = false;
  }

  onAvatarSelected(event: Event): void {
    const input = event.target as HTMLInputElement;
    if (!input.files || input.files.length === 0) return;
    const file = input.files[0];
    this.profileError = '';
    this.authService.uploadAvatar(file).subscribe({
      next: () => {
        this.notificationService.notifySuccess('Profile Updated', 'Display picture updated.', 'system');
      },
      error: (err) => {
        this.profileError = err?.error?.detail || 'Failed to upload display picture.';
      }
    });
  }

  removeAvatar(): void {
    this.authService.deleteAvatar().subscribe({
      next: () => {
        this.notificationService.notifyInfo('Profile Updated', 'Display picture removed.', 'system');
      },
      error: (err) => {
        this.profileError = err?.error?.detail || 'Failed to remove display picture.';
      }
    });
  }

  saveProfile(): void {
    if (!this.editUsername.trim() || !this.editEmail.trim()) {
      this.profileError = 'Username and email are required.';
      return;
    }
    this.savingProfile = true;
    this.profileError = '';
    this.authService.updateProfile({
      username: this.editUsername.trim(),
      email: this.editEmail.trim(),
      display_name: this.editDisplayName.trim()
    }).subscribe({
      next: () => {
        this.savingProfile = false;
        this.profileModalOpen = false;
        this.notificationService.notifySuccess('Profile Updated', 'Your profile details were saved.', 'system');
      },
      error: (err) => {
        this.savingProfile = false;
        this.profileError = err?.error?.detail || 'Failed to save profile.';
      }
    });
  }

  @HostListener('document:click', ['$event'])
  onDocumentClick(event: MouseEvent): void {
    if ((this.notifOpen || this.invitesOpen) && !this.elementRef.nativeElement.contains(event.target)) {
      this.notifOpen = false;
      this.invitesOpen = false;
    }
  }

  toggleNotifications(event: MouseEvent): void {
    event.stopPropagation();
    this.invitesOpen = false;
    this.notifOpen = !this.notifOpen;
  }

  toggleInvites(event: MouseEvent): void {
    event.stopPropagation();
    this.notifOpen = false;
    this.invitesOpen = !this.invitesOpen;
  }

  acceptInvite(inv: AppNotification): void {
    this.notificationService.respondToInvite(inv, 'accept');
    this.invitesOpen = false;
    this.router.navigate(['/dashboard']);
  }

  declineInvite(inv: AppNotification): void {
    this.notificationService.respondToInvite(inv, 'decline');
  }

  removeNotif(event: MouseEvent, id: string): void {
    event.preventDefault();
    event.stopPropagation();
    this.notificationService.removeNotification(id);
  }

  trackByNotifId(_index: number, item: AppNotification): string {
    return item.id;
  }

  onNotificationClick(n: AppNotification): void {
    this.notificationService.markAsRead(n.id);
    this.notifOpen = false;
    if (n.route) {
      this.router.navigateByUrl(n.route);
    }
  }

  formatTime(iso: string): string {
    const d = new Date(iso);
    if (isNaN(d.getTime())) return '';
    return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  }

  formatDuration(ms?: number | null): string {
    if (ms === undefined || ms === null) return '';
    if (ms < 1000) return `${Math.round(ms)} ms`;
    return `${(ms / 1000).toFixed(2)} s`;
  }

  logout(): void {
    this.authService.logout();
    this.router.navigate(['/auth/login']);
  }
}
