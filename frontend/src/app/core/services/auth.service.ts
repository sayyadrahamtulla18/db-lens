import { Injectable, inject, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable, tap } from 'rxjs';
import { AuthResponse, LoginRequest, RegisterRequest, User } from '../models/auth.models';
import { getCoreApiBase, getEngineApiBase } from '../config/api-endpoints';

@Injectable({
  providedIn: 'root'
})
export class AuthService {
  private http = inject(HttpClient);
  private baseUrl = `${getCoreApiBase()}/auth`;
  private profileUrl = `${getEngineApiBase()}/profile`;

  private tokenKey = 'dblens_token';
  private userKey = 'dblens_user';

  currentUser = signal<User | null>(this.getStoredUser());
  isAuthenticated = signal<boolean>(!!this.getToken());

  getToken(): string | null {
    if (typeof localStorage === 'undefined') return null;
    return localStorage.getItem(this.tokenKey);
  }

  private getStoredUser(): User | null {
    if (typeof localStorage === 'undefined') return null;
    const data = localStorage.getItem(this.userKey);
    try {
      return data ? JSON.parse(data) : null;
    } catch {
      return null;
    }
  }

  login(req: LoginRequest): Observable<AuthResponse> {
    return this.http.post<AuthResponse>(`${this.baseUrl}/login`, req).pipe(
      tap(res => this.setSession(res))
    );
  }

  register(req: RegisterRequest): Observable<AuthResponse> {
    return this.http.post<AuthResponse>(`${this.baseUrl}/register`, req).pipe(
      tap(res => this.setSession(res))
    );
  }

  logout(): void {
    const token = this.getToken();
    if (token) {
      this.http.post(`${this.baseUrl}/logout`, {}, {
        headers: { Authorization: `Bearer ${token}` }
      }).subscribe({ error: () => {} });
    }
    if (typeof localStorage !== 'undefined') {
      localStorage.removeItem(this.tokenKey);
      localStorage.removeItem(this.userKey);
    }
    this.currentUser.set(null);
    this.isAuthenticated.set(false);
  }

  private setSession(authResult: AuthResponse): void {
    if (typeof localStorage !== 'undefined') {
      localStorage.setItem(this.tokenKey, authResult.access_token);
      localStorage.setItem(this.userKey, JSON.stringify(authResult.user));
    }
    this.currentUser.set(authResult.user);
    this.isAuthenticated.set(true);
  }

  searchUsers(query: string = ''): Observable<User[]> {
    return this.http.get<User[]>(`${this.baseUrl}/users/search?q=${encodeURIComponent(query)}`);
  }

  updateCurrentUser(patch: Partial<User>): void {
    const current = this.currentUser();
    if (!current) return;
    const updated = { ...current, ...patch };
    if (typeof localStorage !== 'undefined') {
      localStorage.setItem(this.userKey, JSON.stringify(updated));
    }
    this.currentUser.set(updated);
  }

  updateProfile(payload: { display_name?: string; username?: string; email?: string }): Observable<User> {
    return this.http.put<User>(`${this.profileUrl}/me`, payload).pipe(
      tap(u => this.updateCurrentUser(u))
    );
  }

  uploadAvatar(file: File): Observable<User> {
    const formData = new FormData();
    formData.append('file', file, file.name);
    return this.http.post<User>(`${this.profileUrl}/me/avatar`, formData).pipe(
      tap(u => this.updateCurrentUser(u))
    );
  }

  deleteAvatar(): Observable<User> {
    return this.http.delete<User>(`${this.profileUrl}/me/avatar`).pipe(
      tap(u => this.updateCurrentUser(u))
    );
  }

  hasPermission(permission: string): boolean {
    const user = this.currentUser();
    if (!user) return false;
    const role = (user.role || 'user').toLowerCase();

    if (role === 'admin') return true;
    return permission !== 'admin';
  }

  hasAnyPermission(permissions: string[]): boolean {
    return permissions.some(p => this.hasPermission(p));
  }

  isReadOnlyRole(): boolean {
    const role = (this.currentUser()?.role || 'user').toLowerCase();
    return role === 'analyst' || role === 'auditor' || role === 'project_viewer';
  }

  getDefaultRoute(): string {
    if (this.hasPermission('dashboard')) return '/dashboard';
    if (this.hasPermission('comparison')) return '/comparison/1';
    if (this.hasPermission('wizard')) return '/wizard/create';
    if (this.hasPermission('dumps')) return '/dumps';
    if (this.hasPermission('dump_import')) return '/dumps/import';
    if (this.hasAnyPermission(['execution', 'execution_history'])) return '/execution/1';
    if (this.hasPermission('admin')) return '/admin';
    return '/dashboard';
  }
}

