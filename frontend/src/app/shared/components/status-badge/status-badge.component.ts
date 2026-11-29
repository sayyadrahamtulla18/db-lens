import { Component, Input } from '@angular/core';
import { CommonModule } from '@angular/common';

@Component({
  selector: 'app-status-badge',
  standalone: true,
  imports: [CommonModule],
  template: `
    <span class="badge" [ngClass]="badgeClass">
      <span class="indicator"></span>
      {{ label }}
    </span>
  `,
  styles: [`
    .badge {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      font-size: 0.75rem;
      font-weight: 600;
      padding: 3px 8px;
      border-radius: 9999px;
      line-height: 1.2;
    }
    .indicator {
      width: 6px;
      height: 6px;
      border-radius: 50%;
      background: currentColor;
    }
    .badge-success { background: var(--success-light, #ecfdf5); color: var(--success-text, #065f46); border: 1px solid var(--success-border, #a7f3d0); }
    .badge-warning { background: var(--warning-light, #fffbeb); color: var(--warning-text, #92400e); border: 1px solid var(--warning-border, #fde68a); }
    .badge-danger  { background: var(--danger-light, #fef2f2);  color: var(--danger-text, #991b1b);  border: 1px solid var(--danger-border, #fecaca); }
    .badge-info    { background: var(--primary-light, #eff6ff); color: var(--primary, #2563eb);      border: 1px solid var(--primary-border, #bfdbfe); }
    .badge-muted   { background: #f1f5f9; color: #64748b; border: 1px solid #cbd5e1; }
  `]
})
export class StatusBadgeComponent {
  @Input() status: 'SYNCED' | 'DRIFT_DETECTED' | 'FAILED' | 'PENDING' | 'CONNECTED' | string = 'PENDING';
  @Input() customLabel?: string;

  get label(): string {
    if (this.customLabel) return this.customLabel;
    switch (this.status) {
      case 'SYNCED': return 'Synced';
      case 'DRIFT_DETECTED': return 'Drift Detected';
      case 'CONNECTED': return 'Connected';
      case 'FAILED': return 'Failed';
      default: return 'Pending';
    }
  }

  get badgeClass(): string {
    switch (this.status) {
      case 'SYNCED':
      case 'CONNECTED':
        return 'badge-success';
      case 'DRIFT_DETECTED':
        return 'badge-warning';
      case 'FAILED':
        return 'badge-danger';
      case 'INFO':
        return 'badge-info';
      default:
        return 'badge-muted';
    }
  }
}

