import { inject } from '@angular/core';
import { ActivatedRouteSnapshot, CanActivateFn, Router } from '@angular/router';
import { AuthService } from '../services/auth.service';

export const authGuard: CanActivateFn = () => {
  const authService = inject(AuthService);
  const router = inject(Router);

  if (authService.isAuthenticated()) {
    return true;
  }

  // Not logged in -> redirect to login
  router.navigate(['/auth/login']);
  return false;
};

export const permissionGuard: CanActivateFn = (route: ActivatedRouteSnapshot) => {
  const authService = inject(AuthService);
  const router = inject(Router);

  if (!authService.isAuthenticated()) {
    router.navigate(['/auth/login']);
    return false;
  }

  const required = route.data['permissions'] as string[] | undefined;
  if (!required || required.length === 0) {
    return true;
  }

  if (authService.hasAnyPermission(required)) {
    return true;
  }

  router.navigate([authService.getDefaultRoute()]);
  return false;
};
