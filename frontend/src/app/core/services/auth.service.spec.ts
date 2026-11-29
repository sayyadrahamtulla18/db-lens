import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { AuthService } from './auth.service';
import { AuthResponse } from '../models/auth.models';

describe('AuthService', () => {
  let service: AuthService;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    localStorage.clear();
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()]
    });
    service = TestBed.inject(AuthService);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify();
    localStorage.clear();
  });

  it('should persist token and user signals on login', () => {
    const mockResponse: AuthResponse = {
      access_token: 'jwt-token-123',
      token_type: 'bearer',
      user: { id: 1, username: 'admin', email: 'admin@dblens.io', role: 'admin', created_at: '2026-01-01T00:00:00Z' }
    };

    service.login({ username_or_email: 'admin', password: 'secret' }).subscribe(res => {
      expect(res.access_token).toBe('jwt-token-123');
    });

    const req = httpMock.expectOne(r => r.url.endsWith('/api/auth/login') && r.method === 'POST');
    req.flush(mockResponse);

    expect(service.getToken()).toBe('jwt-token-123');
    expect(service.isAuthenticated()).toBeTrue();
    expect(service.currentUser()?.username).toBe('admin');
  });

  it('should clear session and notify backend on logout', () => {
    localStorage.setItem('dblens_token', 'jwt-token-123');
    service.isAuthenticated.set(true);

    service.logout();

    const req = httpMock.expectOne(r => r.url.endsWith('/api/auth/logout') && r.method === 'POST');
    expect(req.request.headers.get('Authorization')).toBe('Bearer jwt-token-123');
    req.flush({ success: true });

    expect(service.getToken()).toBeNull();
    expect(service.isAuthenticated()).toBeFalse();
    expect(service.currentUser()).toBeNull();
  });
});
