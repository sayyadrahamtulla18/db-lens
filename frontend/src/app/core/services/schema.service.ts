import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable, catchError } from 'rxjs';
import { ConnectionTestResult, DatabaseConnection } from '../models/schema.models';
import { ProjectService } from './project.service';
import { getCoreApiBase } from '../config/api-endpoints';

@Injectable({
  providedIn: 'root'
})
export class SchemaService {
  private http = inject(HttpClient);
  private projectService = inject(ProjectService);
  private baseUrl = typeof window !== 'undefined' && (window as any).__API_BASE_URL__
    ? (window as any).__API_BASE_URL__
    : getCoreApiBase();

  testConnection(database: DatabaseConnection): Observable<ConnectionTestResult> {
    return this.http.post<ConnectionTestResult>(`${this.baseUrl}/database/test`, database).pipe(
      catchError(() => this.projectService.testConnection(database))
    );
  }
}
