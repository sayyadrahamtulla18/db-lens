import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { of } from 'rxjs';
import { DashboardComponent } from './dashboard.component';
import { ProjectService } from '../../core/services/project.service';

describe('DashboardComponent', () => {
  const mockProjectService = {
    getProjects: () =>
      of([
        {
          id: 1,
          user_id: 1,
          name: 'Core Sync',
          source_config: { engine: 'postgresql', host: 'db1', port: 5432, database: 'src', username: 'u1' },
          target_config: { engine: 'mysql', host: 'db2', port: 3306, database: 'tgt', username: 'u2' },
          status: 'DRIFT_DETECTED',
          created_at: '2026-01-01T00:00:00Z'
        }
      ]),
    getReports: () =>
      of({
        items: [],
        total: 0,
        page: 1,
        page_size: 5,
        total_pages: 1,
        has_next: false,
        has_prev: false
      })
  };

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [DashboardComponent],
      providers: [
        provideRouter([]),
        { provide: ProjectService, useValue: mockProjectService }
      ]
    }).compileComponents();
  });

  it('should create and load projects on init', () => {
    const fixture = TestBed.createComponent(DashboardComponent);
    const component = fixture.componentInstance;
    fixture.detectChanges();

    expect(component).toBeTruthy();
    expect(component.projects.length).toBe(1);
    expect(component.projects[0].name).toBe('Core Sync');
  });
});
