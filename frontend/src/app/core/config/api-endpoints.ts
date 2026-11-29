/**
 * Centralized API base-URL resolver.
 * When running via `ng serve` on port 4200 without a dev proxy, routes directly to
 * Spring Boot (:8080) or Python Engine (:8000); behind NGINX gateway, uses relative `/api`.
 */
function isLocalNgServe(): boolean {
  return typeof window !== 'undefined' && window.location.port === '4200';
}

export function getCoreApiBase(): string {
  return isLocalNgServe() ? 'http://localhost:8080/api' : '/api';
}

export function getEngineApiBase(): string {
  return isLocalNgServe() ? 'http://localhost:8000/api' : '/api';
}
