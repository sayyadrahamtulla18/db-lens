import { Component, Input } from '@angular/core';
import { CommonModule } from '@angular/common';

@Component({
  selector: 'app-diff-card',
  standalone: true,
  imports: [CommonModule],
  template: `
    <div class="diff-card" [class.is-expanded]="isExpanded" [class.severity-danger]="severity === 'danger'" [class.severity-warning]="severity === 'warning'">
      <div class="diff-card-header" (click)="toggle()">
        <div class="header-left">
          <span class="chevron" [class.rotated]="isExpanded">▶</span>
          <span class="object-icon">🗄️</span>
          <span class="table-name">{{ title }}</span>
          <span class="diff-badge" [ngClass]="'badge-' + severity">{{ diffCount }} difference{{ diffCount === 1 ? '' : 's' }}</span>
        </div>
        <div class="header-right">
          <span class="source-tag">Source: {{ sourceDesc }}</span>
          <span class="arrow-sep">➔</span>
          <span class="target-tag">Target: {{ targetDesc }}</span>
        </div>
      </div>

      <div class="diff-card-body" *ngIf="isExpanded">
        <ng-content></ng-content>
      </div>
    </div>
  `,
  styles: [`
    .diff-card {
      background: var(--bg-card, #ffffff);
      border-radius: 10px;
      border: 1px solid var(--border-light, #e2e8f0);
      margin-bottom: 0.75rem;
      overflow: hidden;
      transition: all 0.2s ease;
    }
    .diff-card:hover {
      border-color: #cbd5e1;
      box-shadow: 0 2px 4px rgba(0,0,0,0.04);
    }
    .severity-warning { border-left: 4px solid #f59e0b; }
    .severity-danger  { border-left: 4px solid #ef4444; }
    .diff-card-header {
      padding: 0.85rem 1.25rem;
      display: flex;
      align-items: center;
      justify-content: space-between;
      cursor: pointer;
      user-select: none;
      background: var(--bg-card, #ffffff);
    }
    .diff-card-header:hover {
      background: var(--bg-subtle, #f8fafc);
    }
    .header-left {
      display: flex;
      align-items: center;
      gap: 0.65rem;
    }
    .chevron {
      font-size: 0.75rem;
      color: #64748b;
      transition: transform 0.2s ease;
    }
    .chevron.rotated {
      transform: rotate(90deg);
    }
    .table-name {
      font-weight: 700;
      color: var(--text-primary, #0f172a);
      font-size: 0.95rem;
    }
    .diff-badge {
      font-size: 0.75rem;
      padding: 2px 8px;
      border-radius: 9999px;
      font-weight: 600;
    }
    .badge-warning { background: #fffbeb; color: #92400e; border: 1px solid #fde68a; }
    .badge-danger  { background: #fef2f2; color: #991b1b; border: 1px solid #fecaca; }
    .badge-info    { background: #eff6ff; color: #1e40af; border: 1px solid #bfdbfe; }
    .header-right {
      display: flex;
      align-items: center;
      gap: 0.5rem;
      font-size: 0.8rem;
    }
    .source-tag { color: #2563eb; font-weight: 600; }
    .target-tag { color: #059669; font-weight: 600; }
    .arrow-sep { color: #94a3b8; }
    .diff-card-body {
      padding: clamp(0.75rem, 1.5vw, 1.25rem);
      border-top: 1px solid var(--border-light, #e2e8f0);
      background: var(--bg-subtle, #f8fafc);
      overflow-x: auto;
      -webkit-overflow-scrolling: touch;
    }

    @media (max-width: 640px) {
      .diff-card-header {
        flex-direction: column;
        align-items: flex-start;
        gap: 0.5rem;
      }
      .header-left {
        flex-wrap: wrap;
      }
      .header-right {
        padding-left: 1.4rem;
        font-size: 0.75rem;
        flex-wrap: wrap;
      }
    }

    @media (min-width: 2200px) {
      .table-name {
        font-size: 1.25rem;
      }
      .diff-badge {
        font-size: 0.95rem;
        padding: 4px 12px;
      }
      .header-right {
        font-size: 1.05rem;
      }
      .diff-card-header {
        padding: 1.25rem 1.75rem;
      }
    }
  `]
})
export class DiffCardComponent {
  @Input() title = 'Table';
  @Input() diffCount = 0;
  @Input() severity: 'warning' | 'danger' | 'info' = 'warning';
  @Input() sourceDesc = 'Present';
  @Input() targetDesc = 'Missing / Altered';
  @Input() isExpanded = false;

  toggle(): void {
    this.isExpanded = !this.isExpanded;
  }
}

