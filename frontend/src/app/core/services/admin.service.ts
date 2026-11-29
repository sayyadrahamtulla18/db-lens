import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import { User, AdminStats, AdminCreateUserRequest } from '../models/auth.models';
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

  createUser(req: AdminCreateUserRequest): Observable<User> {
    return this.http.post<User>(`${this.baseUrl}/users`, req);
  }

  updateUserRole(userId: number, role: string): Observable<User> {
    return this.http.put<User>(`${this.baseUrl}/users/${userId}/role`, { role });
  }

  deleteUser(userId: number): Observable<{ message: string; user_id: number }> {
    return this.http.delete<{ message: string; user_id: number }>(`${this.baseUrl}/users/${userId}`);
  }
}
