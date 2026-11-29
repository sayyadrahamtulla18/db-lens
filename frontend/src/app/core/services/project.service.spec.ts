import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ProjectService } from './project.service';

describe('ProjectService', () => {
  let service: ProjectService;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()]
    });
    service = TestBed.inject(ProjectService);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify();
  });

  it('should fetch project list from /api/projects', () => {
    service.getProjects().subscribe(projects => {
      expect(projects.length).toBe(1);
      expect(projects[0].name).toBe('Core Sync');
    });

    const req = httpMock.expectOne(r => r.url.endsWith('/api/projects') && r.method === 'GET');
    req.flush([{ id: 1, name: 'Core Sync' }]);
  });

  it('should serialize source_config and target_config when creating a project', () => {
    service.createProject({
      name: 'PG to MySQL',
      source: { engine: 'postgresql', host: 'db1', port: 5432, database: 'src', username: 'u1' } as any,
      target: { engine: 'mysql', host: 'db2', port: 3306, database: 'tgt', username: 'u2' } as any,
    }).subscribe();

    const req = httpMock.expectOne(r => r.url.endsWith('/api/projects') && r.method === 'POST');
    expect(req.request.body.name).toBe('PG to MySQL');
    expect(req.request.body.source_config.engine).toBe('postgresql');
    expect(req.request.body.target_config.engine).toBe('mysql');
    req.flush({ id: 42, name: 'PG to MySQL' });
  });
});
