import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { AdminService } from './admin.service';

describe('AdminService', () => {
  let service: AdminService;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()]
    });
    service = TestBed.inject(AdminService);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify();
  });

  it('should fetch admin stats', () => {
    service.getStats().subscribe(stats => {
      expect(stats.total_users).toBe(3);
      expect(stats.total_projects).toBe(5);
    });

    const req = httpMock.expectOne(r => r.url.endsWith('/api/admin/stats') && r.method === 'GET');
    req.flush({ total_users: 3, admin_count: 1, total_projects: 5, total_scans: 12, supported_engines: 8, system_status: 'healthy' });
  });

  it('should update user role via PUT', () => {
    service.updateUserRole(7, 'admin').subscribe(user => {
      expect(user.role).toBe('admin');
    });

    const req = httpMock.expectOne(r => r.url.endsWith('/api/admin/users/7/role') && r.method === 'PUT');
    expect(req.request.body).toEqual({ role: 'admin' });
    req.flush({ id: 7, username: 'alice', email: 'alice@dblens.io', role: 'admin', created_at: '2026-01-01T00:00:00Z' });
  });
});
