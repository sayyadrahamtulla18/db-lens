import { TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter } from '@angular/router';
import { of } from 'rxjs';
import { ComparisonComponent } from './comparison.component';
import { ProjectService } from '../../core/services/project.service';

describe('ComparisonComponent', () => {
  const mockProjectService = {
    getReport: () =>
      of({
        id: 7,
        project_name: 'Orders Audit',
        scan_type: 'schema',
        source: { engine: 'postgresql' },
        target: { engine: 'mysql' },
        metrics: {
          missing_tables: 1,
          extra_tables: 0,
          missing_columns: 2,
          extra_columns: 0,
          type_mismatches: 0,
          data_mismatches: 0,
          matching_tables: 4,
          total_tables: 5
        },
        schema_diffs: [],
        data_diffs: []
      })
  };

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [ComparisonComponent],
      providers: [
        provideRouter([]),
        {
          provide: ActivatedRoute,
          useValue: { snapshot: { paramMap: convertToParamMap({ id: '7' }) } }
        },
        { provide: ProjectService, useValue: mockProjectService }
      ]
    }).compileComponents();
  });

  it('should create and load report details on init', () => {
    const fixture = TestBed.createComponent(ComparisonComponent);
    const component = fixture.componentInstance;
    fixture.detectChanges();

    expect(component).toBeTruthy();
    expect(component.reportId).toBe(7);
    expect(component.isSchemaOnly).toBeTrue();
  });
});
