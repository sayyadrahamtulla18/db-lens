import { Component, Input } from '@angular/core';
import { CommonModule } from '@angular/common';
import { getEngineApiBase } from '../../../core/config/api-endpoints';

@Component({
  selector: 'app-export-dropdown',
  standalone: true,
  imports: [CommonModule],
  template: `
    <div class="dropdown" (click)="$event.stopPropagation()">
      <button type="button" class="btn-export" (click)="toggleDropdown()">
        <span>📥 Export Report</span>
        <span class="arrow-down">▾</span>
      </button>

      <div class="dropdown-menu" *ngIf="isOpen">
        <a class="dropdown-item" (click)="download('html')">
          <span class="icon">🌐</span>
          <div>
            <div class="item-title">HTML Web Report</div>
            <div class="item-desc">Interactive offline diff dashboard</div>
          </div>
        </a>

        <a class="dropdown-item" (click)="download('pdf')">
          <span class="icon">📄</span>
          <div>
            <div class="item-title">PDF Document (ReportLab)</div>
            <div class="item-desc">Print-ready executive audit summary</div>
          </div>
        </a>

        <a class="dropdown-item" (click)="download('excel')">
          <span class="icon">📊</span>
          <div>
            <div class="item-title">Excel Spreadsheet (openpyxl)</div>
            <div class="item-desc">Data sheets for columns & data drift</div>
          </div>
        </a>
      </div>
    </div>
  `,
  styles: [`
    .dropdown {
      position: relative;
      display: inline-block;
    }
    .btn-export {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      padding: 0.55rem 1rem;
      border-radius: 8px;
      font-weight: 600;
      font-size: 0.875rem;
      border: 1px solid var(--border-light, #cbd5e1);
      background: var(--bg-card, #ffffff);
      color: var(--text-primary, #0f172a);
      cursor: pointer;
      box-shadow: 0 1px 2px rgba(0,0,0,0.05);
      transition: all 0.15s ease;
    }
    .btn-export:hover {
      background: #f8fafc;
      border-color: #94a3b8;
    }
    .arrow-down { font-size: 0.75rem; color: #64748b; }
    .dropdown-menu {
      position: absolute;
      right: 0;
      top: calc(100% + 6px);
      width: 280px;
      max-width: calc(100vw - 2rem);
      background: var(--bg-card, #ffffff);
      border-radius: 10px;
      box-shadow: 0 10px 15px -3px rgba(0, 0, 0, 0.1), 0 4px 6px -2px rgba(0, 0, 0, 0.05);
      border: 1px solid var(--border-light, #e2e8f0);
      padding: 0.5rem;
      z-index: 1000;
      animation: fadeIn 0.15s ease-out;
    }
    @keyframes fadeIn {
      from { opacity: 0; transform: translateY(-4px); }
      to { opacity: 1; transform: translateY(0); }
    }
    .dropdown-item {
      display: flex;
      align-items: flex-start;
      gap: 10px;
      padding: 0.65rem 0.75rem;
      border-radius: 6px;
      cursor: pointer;
      text-decoration: none;
      color: var(--text-primary, #0f172a);
      transition: background 0.15s ease;
    }
    .dropdown-item:hover {
      background: #f1f5f9;
    }
    .icon { font-size: 1.25rem; }
    .item-title { font-weight: 600; font-size: 0.875rem; color: #0f172a; }
    .item-desc  { font-size: 0.75rem; color: #64748b; margin-top: 1px; }

    @media (max-width: 480px) {
      .dropdown {
        width: 100%;
      }
      .btn-export {
        width: 100%;
        justify-content: center;
      }
    }

    @media (min-width: 2200px) {
      .btn-export {
        padding: 0.9rem 1.6rem;
        font-size: 1.15rem;
      }
      .dropdown-menu {
        width: 380px;
        padding: 0.75rem;
      }
      .item-title {
        font-size: 1.1rem;
      }
      .item-desc {
        font-size: 0.95rem;
      }
    }
  `]
})
export class ExportDropdownComponent {
  @Input() reportId: number = 1;
  isOpen = false;

  toggleDropdown(): void {
    this.isOpen = !this.isOpen;
  }

  download(format: 'html' | 'pdf' | 'excel'): void {
    this.isOpen = false;
    const url = `${getEngineApiBase()}/reports/${this.reportId}/export/${format}`;
    window.open(url, '_blank');
  }
}

