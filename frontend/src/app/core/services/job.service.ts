import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable, switchMap, takeWhile, timer } from 'rxjs';
import { getEngineApiBase } from '../config/api-endpoints';

export type AsyncJobStatus = 'PENDING' | 'RUNNING' | 'COMPLETED' | 'FAILED';

export interface JobState {
  job_id: string;
  job_type: string;
  user_id: number;
  label: string;
  status: AsyncJobStatus;
  progress: number;
  step: string;
  logs: string[];
  result?: Record<string, unknown> | null;
  error?: string | null;
  created_at: string;
  updated_at: string;
}

@Injectable({
  providedIn: 'root',
})
export class JobService {
  private readonly http = inject(HttpClient);
  private readonly baseUrl = `${getEngineApiBase()}/jobs`;

  enqueueComparison(payload: Record<string, unknown>): Observable<JobState> {
    return this.http.post<JobState>(`${this.baseUrl}/comparisons`, payload);
  }

  enqueueDump(payload: Record<string, unknown>): Observable<JobState> {
    return this.http.post<JobState>(`${this.baseUrl}/dumps`, payload);
  }

  enqueueMigration(payload: Record<string, unknown>): Observable<JobState> {
    return this.http.post<JobState>(`${this.baseUrl}/migrations`, payload);
  }

  getJobStatus(jobId: string): Observable<JobState> {
    return this.http.get<JobState>(`${this.baseUrl}/${jobId}`);
  }

  listRecentJobs(limit = 25): Observable<JobState[]> {
    return this.http.get<JobState[]>(`${this.baseUrl}?limit=${limit}`);
  }

  /**
   * Polls a background job until it reaches COMPLETED or FAILED (emitting the terminal state).
   */
  pollJob(jobId: string, intervalMs = 1500): Observable<JobState> {
    return timer(0, intervalMs).pipe(
      switchMap(() => this.getJobStatus(jobId)),
      takeWhile((job) => job.status === 'PENDING' || job.status === 'RUNNING', true)
    );
  }
}
