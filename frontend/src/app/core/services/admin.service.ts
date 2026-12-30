import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import { User, AdminStats, AdminCreateUserRequest, AdminProjectSummary } from '../models/auth.models';
import { getCoreApiBase } from '../config/api-endpoints';

@Injectable({
  providedIn: 'root'
})
export class AdminService {
  private http = inject(HttpClient);
  private baseUrl = `${getCoreApiBase()}/admin`;

  getStats(): Observable<AdminStats> {
    return this.http.get<AdminStats>(`${this.baseUrl}/stats`);
  }

  getUsers(): Observable<User[]> {
    return this.http.get<User[]>(`${this.baseUrl}/users`);
  }

  getProjects(): Observable<AdminProjectSummary[]> {
    return this.http.get<AdminProjectSummary[]>(`${this.baseUrl}/projects`);
  }

  createUser(req: AdminCreateUserRequest): Observable<User> {
    return this.http.post<User>(`${this.baseUrl}/users`, req);
  }

  updateUserIdentity(userId: number, username: string, email: string): Observable<User> {
    return this.http.put<User>(`${this.baseUrl}/users/${userId}`, { username, email });
  }

  updateUserRole(
    userId: number,
    role: string,
    custom_permissions?: string[],
    allowed_project_ids?: number[]
  ): Observable<User> {
    return this.http.put<User>(`${this.baseUrl}/users/${userId}/role`, {
      role,
      custom_permissions,
      allowed_project_ids
    });
  }

  deleteUser(userId: number): Observable<{ message: string; user_id: number }> {
    return this.http.delete<{ message: string; user_id: number }>(`${this.baseUrl}/users/${userId}`);
  }
}
