import { TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter } from '@angular/router';
import { of } from 'rxjs';
import { ExecutionComponent } from './execution.component';
import { ProjectService } from '../../core/services/project.service';

describe('ExecutionComponent', () => {
  const mockProjectService = {
    getReport: () =>
      of({
        id: 5,
        target: { database: 'target_pg' }
      }),
    generateMigration: () =>
      of({
        statements: [
          { sql: 'ALTER TABLE orders ADD COLUMN note TEXT;', table: 'orders', risk: 'LOW', type: 'ADD_COLUMN' }
        ]
      }),
    getMigrationHistory: () => of([])
  };

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [ExecutionComponent],
      providers: [
        provideRouter([]),
        {
          provide: ActivatedRoute,
          useValue: {
            snapshot: {
              paramMap: convertToParamMap({ id: '5' }),
              queryParamMap: convertToParamMap({})
            }
          }
        },
        { provide: ProjectService, useValue: mockProjectService }
      ]
    }).compileComponents();
  });

  it('should create and load staged migration statements', () => {
    const fixture = TestBed.createComponent(ExecutionComponent);
    const component = fixture.componentInstance;
    fixture.detectChanges();

    expect(component).toBeTruthy();
    expect(component.reportId).toBe(5);
    expect(component.statements.length).toBeGreaterThan(0);
  });
});
