import { Component, Input, Output, EventEmitter, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { SchemaService } from '../../../core/services/schema.service';
import { DatabaseConnection, DatabaseType } from '../../../core/models/schema.models';
import { SanitizeInputDirective } from '../../../core/directives/sanitize-input.directive';

@Component({
  selector: 'app-connection-tester',
  standalone: true,
  imports: [CommonModule, FormsModule, SanitizeInputDirective],
  template: `
    <div class="connection-card" [class.source-theme]="role === 'Source'" [class.target-theme]="role === 'Target'">
      <div class="card-header">
        <div class="title-wrap">
          <span class="role-badge" [class.badge-source]="role === 'Source'" [class.badge-target]="role === 'Target'">
            {{ role }}
          </span>
          <h4>{{ title || role + ' Database' }}</h4>
        </div>

        <div class="status-indicator" *ngIf="testStatus">
          <span *ngIf="testStatus === 'testing'" class="spinner"></span>
          <span *ngIf="testStatus === 'success'" class="tag-success">🟢 Connected ({{ latency }}ms)</span>
          <span *ngIf="testStatus === 'failed'" class="tag-danger">🔴 Connection Failed</span>
        </div>
      </div>

      <div class="form-grid">
        <div class="form-group full-width">
          <label>Engine Type</label>
          <select [(ngModel)]="connection.type" (ngModelChange)="onTypeChange($event)">
            <option value="MYSQL">MySQL (Port 3306)</option>
            <option value="POSTGRESQL">PostgreSQL (Port 5432)</option>
            <option value="ORACLE">Oracle Database (Port 1521)</option>
            <option value="SQL_SERVER">Microsoft SQL Server (Port 1433)</option>
          </select>
        </div>

        <div class="form-group">
          <label>Host / IP Address</label>
          <input type="text" [(ngModel)]="connection.host" placeholder="e.g. 127.0.0.1 or db.internal">
        </div>

        <div class="form-group">
          <label>Port</label>
          <input type="number" [(ngModel)]="connection.port" placeholder="3306">
        </div>

        <div class="form-group">
          <label>Database / Schema Name</label>
          <input type="text" [(ngModel)]="connection.database" placeholder="e.g. app_production">
        </div>

        <div class="form-group">
          <label>Username</label>
          <input type="text" [(ngModel)]="connection.username" placeholder="db_user">
        </div>

        <div class="form-group full-width">
          <label>Password</label>
          <input type="password" [(ngModel)]="connection.password" placeholder="••••••••">
        </div>
      </div>

      <div *ngIf="errorMessage" class="error-banner">
        ⚠️ {{ errorMessage }}
      </div>

      <div class="card-footer">
        <button type="button" class="btn-test" (click)="testConnection()" [disabled]="testStatus === 'testing'">
          <span *ngIf="testStatus === 'testing'" class="spinner-small"></span>
          {{ testStatus === 'testing' ? 'Testing...' : 'Test Connection' }}
        </button>
      </div>
    </div>
  `,
  styles: [`
    .connection-card {
      background: var(--bg-card, #ffffff);
      border-radius: 14px;
      padding: clamp(1.25rem, 2vw, 1.75rem);
      border: 1px solid var(--border-light, #e2e8f0);
      box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.05);
      transition: all 0.2s ease;
    }
    :host-context([data-theme='dark']) .connection-card,
    :host-context(.dark-theme) .connection-card {
      background: rgba(17, 26, 46, 0.9);
      border-color: rgba(45, 59, 85, 0.85);
      box-shadow: 0 12px 30px -5px rgba(0, 0, 0, 0.5), inset 0 1px 0 rgba(255, 255, 255, 0.05);
      backdrop-filter: blur(14px);
    }
    .source-theme { border-top: 4px solid var(--source-color, #2563eb); }
    .target-theme { border-top: 4px solid var(--target-color, #059669); }
    :host-context([data-theme='dark']) .source-theme,
    :host-context(.dark-theme) .source-theme {
      border-top: 4px solid #60a5fa;
      box-shadow: 0 -4px 14px rgba(96, 165, 250, 0.2);
    }
    :host-context([data-theme='dark']) .target-theme,
    :host-context(.dark-theme) .target-theme {
      border-top: 4px solid #34d399;
      box-shadow: 0 -4px 14px rgba(52, 211, 153, 0.2);
    }
    .card-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 1.25rem;
    }
    .title-wrap {
      display: flex;
      align-items: center;
      gap: 0.75rem;
    }
    .title-wrap h4 {
      margin: 0;
      font-size: 1.15rem;
      font-weight: 800;
      color: var(--text-primary, #0f172a);
    }
    :host-context([data-theme='dark']) .title-wrap h4,
    :host-context(.dark-theme) .title-wrap h4 {
      color: #f8fafc;
    }
    .role-badge {
      font-size: 0.75rem;
      font-weight: 800;
      text-transform: uppercase;
      padding: 3px 10px;
      border-radius: 6px;
      letter-spacing: 0.04em;
    }
    .badge-source { background: #eff6ff; color: #2563eb; }
    .badge-target { background: #ecfdf5; color: #059669; }
    :host-context([data-theme='dark']) .badge-source,
    :host-context(.dark-theme) .badge-source {
      background: rgba(59, 130, 246, 0.2);
      color: #93c5fd;
      border: 1px solid rgba(59, 130, 246, 0.4);
    }
    :host-context([data-theme='dark']) .badge-target,
    :host-context(.dark-theme) .badge-target {
      background: rgba(16, 185, 129, 0.2);
      color: #6ee7b7;
      border: 1px solid rgba(16, 185, 129, 0.4);
    }
    .status-indicator {
      font-size: 0.8rem;
      font-weight: 600;
      display: flex;
      align-items: center;
      gap: 6px;
    }
    .tag-success { color: #065f46; background: #ecfdf5; padding: 4px 8px; border-radius: 6px; }
    .tag-danger  { color: #991b1b; background: #fef2f2; padding: 4px 8px; border-radius: 6px; }
    :host-context([data-theme='dark']) .tag-success,
    :host-context(.dark-theme) .tag-success {
      color: #6ee7b7;
      background: rgba(16, 185, 129, 0.2);
      border: 1px solid rgba(16, 185, 129, 0.4);
    }
    :host-context([data-theme='dark']) .tag-danger,
    :host-context(.dark-theme) .tag-danger {
      color: #fca5a5;
      background: rgba(239, 68, 68, 0.2);
      border: 1px solid rgba(239, 68, 68, 0.4);
    }
    .form-grid {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 1.15rem;
    }
    .full-width { grid-column: span 2; }
    .form-group label {
      display: block;
      font-size: 0.825rem;
      font-weight: 700;
      color: var(--text-secondary, #475569);
      margin-bottom: 0.4rem;
    }
    :host-context([data-theme='dark']) .form-group label,
    :host-context(.dark-theme) .form-group label {
      color: #cbd5e1;
    }
    .form-group input, .form-group select {
      width: 100%;
      padding: 0.65rem 0.85rem;
      border-radius: 8px;
      border: 1px solid var(--border-light, #cbd5e1);
      background: var(--bg-input, #ffffff);
      color: var(--text-primary, #0f172a);
      font-size: 0.9rem;
      box-sizing: border-box;
      transition: all 0.2s ease;
    }
    :host-context([data-theme='dark']) .form-group input,
    :host-context([data-theme='dark']) .form-group select,
    :host-context(.dark-theme) .form-group input,
    :host-context(.dark-theme) .form-group select {
      background: #0b1120;
      border-color: #2d3b55;
      color: #f8fafc;
    }
    .form-group input:focus, .form-group select:focus {
      outline: none;
      border-color: var(--primary, #2563eb);
      box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.15);
    }
    :host-context([data-theme='dark']) .form-group input:focus,
    :host-context([data-theme='dark']) .form-group select:focus,
    :host-context(.dark-theme) .form-group input:focus,
    :host-context(.dark-theme) .form-group select:focus {
      border-color: #60a5fa;
      box-shadow: 0 0 0 3px rgba(96, 165, 250, 0.25);
      background: #0f172a;
    }
    .error-banner {
      margin-top: 1rem;
      padding: 0.75rem 1rem;
      border-radius: 8px;
      background: #fef2f2;
      border: 1px solid #fecaca;
      color: #991b1b;
      font-size: 0.85rem;
    }
    :host-context([data-theme='dark']) .error-banner,
    :host-context(.dark-theme) .error-banner {
      background: rgba(239, 68, 68, 0.15);
      border-color: #991b1b;
      color: #fca5a5;
    }
    .card-footer {
      margin-top: 1.5rem;
      display: flex;
      justify-content: flex-end;
    }
    @media (max-width: 640px) {
      .form-grid {
        grid-template-columns: 1fr;
      }
      .full-width {
        grid-column: span 1;
      }
      .card-header {
        flex-direction: column;
        align-items: flex-start;
        gap: 0.5rem;
      }
    }
    .btn-test {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      padding: 0.6rem 1.25rem;
      border-radius: 8px;
      border: 1px solid var(--border-light, #cbd5e1);
      background: var(--bg-subtle, #f8fafc);
      font-weight: 700;
      font-size: 0.875rem;
      cursor: pointer;
      color: var(--text-primary, #0f172a);
      transition: all 0.2s ease;
    }
    :host-context([data-theme='dark']) .btn-test,
    :host-context(.dark-theme) .btn-test {
      background: #1e293b;
      border-color: #334155;
      color: #f8fafc;
    }
    .btn-test:hover:not(:disabled) {
      background: #f1f5f9;
      border-color: #94a3b8;
    }
    :host-context([data-theme='dark']) .btn-test:hover:not(:disabled),
    :host-context(.dark-theme) .btn-test:hover:not(:disabled) {
      background: #27364b;
      border-color: #475569;
      box-shadow: 0 4px 12px rgba(0, 0, 0, 0.4);
    }
    .spinner-small {
      width: 12px;
      height: 12px;
      border: 2px solid #94a3b8;
      border-top-color: #2563eb;
      border-radius: 50%;
      animation: spin 0.8s linear infinite;
    }
    @keyframes spin { to { transform: rotate(360deg); } }
  `]
})
export class ConnectionTesterComponent {
  private schemaService = inject(SchemaService);

  @Input() role: 'Source' | 'Target' = 'Source';
  @Input() title = '';
  @Input() connection: DatabaseConnection = {
    type: 'MYSQL',
    host: '127.0.0.1',
    port: 3306,
    database: '',
    username: 'root',
    password: ''
  };

  @Output() connectionTested = new EventEmitter<{ success: boolean; connection: DatabaseConnection }>();

  testStatus: 'idle' | 'testing' | 'success' | 'failed' = 'idle';
  latency = 0;
  errorMessage = '';

  onTypeChange(newType: DatabaseType): void {
    switch (newType) {
      case 'MYSQL': this.connection.port = 3306; break;
      case 'POSTGRESQL': this.connection.port = 5432; break;
      case 'ORACLE': this.connection.port = 1521; break;
      case 'SQL_SERVER': this.connection.port = 1433; break;
    }
  }

  testConnection(): void {
    this.testStatus = 'testing';
    this.errorMessage = '';
    const start = performance.now();

    this.schemaService.testConnection(this.connection).subscribe({
      next: (res) => {
        this.latency = Math.round(performance.now() - start);
        if (res.connected || res.success) {
          this.testStatus = 'success';
          this.connectionTested.emit({ success: true, connection: this.connection });
        } else {
          this.testStatus = 'failed';
          this.errorMessage = res.message || 'Unable to establish database connection.';
          this.connectionTested.emit({ success: false, connection: this.connection });
        }
      },
      error: (err) => {
        this.latency = Math.round(performance.now() - start);
        this.testStatus = 'failed';
        this.errorMessage = err.error?.message || err.message || 'Connection timeout or invalid credentials.';
        this.connectionTested.emit({ success: false, connection: this.connection });
      }
    });
  }
}

