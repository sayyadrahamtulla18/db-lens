import { Injectable, computed, inject, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { interval } from 'rxjs';
import { getEngineApiBase } from '../config/api-endpoints';
import { AuthService } from './auth.service';

export type NotificationType = 'success' | 'error' | 'info';
export type NotificationCategory = 'diff' | 'dump' | 'import' | 'migration' | 'system';

export interface AppNotification {
  id: string;
  backendId?: number;
  projectId?: number;
  taskKey?: string;
  kind: 'project_invite' | 'project_event' | 'local';
  status?: string;
  progress?: number;
  durationMs?: number;
  title: string;
  message: string;
  type: NotificationType;
  category: NotificationCategory;
  timestamp: string;
  read: boolean;
  route?: string;
}

interface BackendNotificationRow {
  id: number;
  project_id?: number;
  kind: 'project_invite' | 'project_event';
  title: string;
  message: string;
  status: string;
  progress?: number;
  duration_ms?: number;
  is_read: boolean;
  route?: string;
  created_at: string;
}

const STORAGE_KEY = 'dblens_notifications';
const MAX_NOTIFICATIONS = 60;

@Injectable({
  providedIn: 'root'
})
export class NotificationService {
  private http = inject(HttpClient);
  private authService = inject(AuthService);
  private baseUrl = `${getEngineApiBase()}/notifications`;

  private readonly _notifications = signal<AppNotification[]>(this.loadFromStorage());
  private readonly _toasts = signal<AppNotification[]>([]);
  private seenBackendIds = new Set<number>(
    this._notifications()
      .map(n => n.backendId)
      .filter((id): id is number => typeof id === 'number')
  );

  readonly notifications = this._notifications.asReadonly();
  readonly toasts = this._toasts.asReadonly();

  readonly eventNotifications = computed(() =>
    this._notifications().filter(n => n.kind !== 'project_invite')
  );
  readonly projectInvites = computed(() =>
    this._notifications().filter(n => n.kind === 'project_invite')
  );

  readonly unreadCount = computed(() =>
    this.eventNotifications().filter(n => !n.read).length
  );
  readonly unreadInvitesCount = computed(() =>
    this.projectInvites().filter(n => !n.read || n.status === 'pending').length
  );

  constructor() {
    if (typeof window !== 'undefined') {
      setTimeout(() => this.syncFromBackend(), 800);
      interval(2500).subscribe(() => this.syncFromBackend());
    }
  }

  syncFromBackend(): void {
    if (!this.authService.isAuthenticated()) return;
    this.http.get<BackendNotificationRow[]>(this.baseUrl).subscribe({
      next: (rows) => {
        if (!Array.isArray(rows)) return;
        const locals = this._notifications().filter(
          n => n.kind === 'local' && !n.taskKey?.startsWith('dump-')
        );
        const mapped: AppNotification[] = rows.map(r => ({
          id: `be-${r.id}`,
          backendId: r.id,
          projectId: r.project_id,
          kind: r.kind,
          status: r.status,
          progress: r.progress ?? 100,
          durationMs: r.duration_ms,
          title: r.title,
          message: r.message,
          type: r.status === 'failed' || r.status === 'declined' ? 'error' : (r.status === 'completed' || r.status === 'accepted' ? 'success' : 'info'),
          category: 'system',
          timestamp: r.created_at,
          read: r.is_read,
          route: r.route
        }));

        // Pop toast for newly arrived unread backend notifications
        for (const item of mapped) {
          if (item.backendId && !this.seenBackendIds.has(item.backendId)) {
            this.seenBackendIds.add(item.backendId);
            if (!item.read) {
              this.pushToast(item);
            }
          }
        }

        const merged = [...mapped, ...locals]
          .sort((a, b) => new Date(b.timestamp).getTime() - new Date(a.timestamp).getTime())
          .slice(0, MAX_NOTIFICATIONS);
        this._notifications.set(merged);
        this.saveToStorage(merged);
      },
      error: () => {}
    });
  }

  notifySuccess(
    title: string,
    message: string,
    category: NotificationCategory = 'system',
    route?: string
  ): void {
    this.addNotification({ title, message, type: 'success', category, route });
  }

  notifyError(
    title: string,
    message: string,
    category: NotificationCategory = 'system',
    route?: string
  ): void {
    this.addNotification({ title, message, type: 'error', category, route });
  }

  notifyInfo(
    title: string,
    message: string,
    category: NotificationCategory = 'system',
    route?: string
  ): void {
    this.addNotification({ title, message, type: 'info', category, route });
  }

  startTaskNotification(
    taskKey: string,
    title: string,
    message: string,
    category: NotificationCategory = 'system',
    route?: string,
    progress: number = 20
  ): void {
    const item: AppNotification = {
      id: `task-${taskKey}`,
      taskKey,
      kind: 'local',
      status: 'in_progress',
      progress,
      title,
      message,
      type: 'info',
      category,
      timestamp: new Date().toISOString(),
      read: false,
      route
    };
    const filtered = this._notifications().filter(n => n.taskKey !== taskKey);
    const updated = [item, ...filtered].slice(0, MAX_NOTIFICATIONS);
    this._notifications.set(updated);
    this.saveToStorage(updated);
  }

  completeTaskNotification(
    taskKey: string,
    success: boolean,
    title: string,
    message: string,
    durationMs: number,
    category: NotificationCategory = 'system',
    route?: string
  ): void {
    const item: AppNotification = {
      id: `task-${taskKey}`,
      taskKey,
      kind: 'local',
      status: success ? 'completed' : 'failed',
      progress: 100,
      durationMs: Math.round(durationMs),
      title,
      message,
      type: success ? 'success' : 'error',
      category,
      timestamp: new Date().toISOString(),
      read: false,
      route
    };
    const filtered = this._notifications().filter(n => n.taskKey !== taskKey);
    const updated = [item, ...filtered].slice(0, MAX_NOTIFICATIONS);
    this._notifications.set(updated);
    this.saveToStorage(updated);
    this.pushToast(item);
  }

  private addNotification(input: {
    title: string;
    message: string;
    type: NotificationType;
    category: NotificationCategory;
    route?: string;
  }): void {
    const item: AppNotification = {
      id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
      kind: 'local',
      status: input.type === 'error' ? 'failed' : (input.type === 'success' ? 'completed' : 'info'),
      title: input.title,
      message: input.message,
      type: input.type,
      category: input.category,
      timestamp: new Date().toISOString(),
      read: false,
      route: input.route
    };

    const updated = [item, ...this._notifications()].slice(0, MAX_NOTIFICATIONS);
    this._notifications.set(updated);
    this.saveToStorage(updated);
    this.pushToast(item);
  }

  private pushToast(item: AppNotification): void {
    this._toasts.update(list => [item, ...list].slice(0, 4));
    setTimeout(() => this.dismissToast(item.id), 5000);
  }

  dismissToast(id: string): void {
    this._toasts.update(list => list.filter(t => t.id !== id));
  }

  markAsRead(id: string): void {
    const target = this._notifications().find(n => n.id === id);
    if (target?.backendId) {
      this.http.post(`${this.baseUrl}/${target.backendId}/read`, {}).subscribe({ error: () => {} });
    }
    const updated = this._notifications().map(n =>
      n.id === id ? { ...n, read: true } : n
    );
    this._notifications.set(updated);
    this.saveToStorage(updated);
  }

  markAllAsRead(kind?: 'project_invite' | 'project_event'): void {
    if (this.authService.isAuthenticated()) {
      const q = kind ? `?kind=${kind}` : '';
      this.http.post(`${this.baseUrl}/read-all${q}`, {}).subscribe({ error: () => {} });
    }
    const updated = this._notifications().map(n =>
      !kind || n.kind === kind || (kind === 'project_event' && n.kind === 'local')
        ? { ...n, read: true }
        : n
    );
    this._notifications.set(updated);
    this.saveToStorage(updated);
  }

  respondToInvite(notif: AppNotification, action: 'accept' | 'decline'): void {
    if (!notif.backendId) return;
    this.http.post(`${this.baseUrl}/${notif.backendId}/respond?action=${action}`, {}).subscribe({
      next: () => {
        const newStatus = action === 'accept' ? 'accepted' : 'declined';
        const updated = this._notifications().map(n =>
          n.id === notif.id ? { ...n, status: newStatus, read: true } : n
        );
        this._notifications.set(updated);
        this.saveToStorage(updated);
      },
      error: () => {}
    });
  }

  removeNotification(id: string): void {
    const target = this._notifications().find(n => n.id === id);
    if (target?.backendId) {
      this.http.delete(`${this.baseUrl}/${target.backendId}`).subscribe({ error: () => {} });
    }
    const updated = this._notifications().filter(n => n.id !== id);
    this._notifications.set(updated);
    this.saveToStorage(updated);
  }

  clearAll(): void {
    this._notifications.set(this._notifications().filter(n => n.kind === 'project_invite'));
    this.saveToStorage(this._notifications());
  }

  private loadFromStorage(): AppNotification[] {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (!raw) return [];
      const parsed = JSON.parse(raw);
      if (!Array.isArray(parsed)) return [];
      const cutoff = Date.now() - 5 * 60 * 1000;
      return parsed.filter((n: AppNotification) => {
        if (n.kind === 'local' && n.taskKey?.startsWith('dump-')) return false;
        if (n.kind === 'local' && n.status === 'in_progress') {
          const ts = new Date(n.timestamp).getTime();
          return !Number.isNaN(ts) && ts > cutoff;
        }
        return true;
      });
    } catch {
      return [];
    }
  }

  private saveToStorage(items: AppNotification[]): void {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(items));
    } catch {
      // Ignore storage quota errors
    }
  }
}
