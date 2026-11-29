import { Routes } from '@angular/router';
import { authGuard } from './core/guards/auth.guard';

export const routes: Routes = [
  { path: '', redirectTo: 'auth/login', pathMatch: 'full' },
  {
    path: 'auth/login',
    loadComponent: () => import('./features/auth/login/login.component').then(m => m.LoginComponent)
  },
  {
    path: 'auth/register',
    loadComponent: () => import('./features/auth/register/register.component').then(m => m.RegisterComponent)
  },
  {
    path: 'dashboard',
    loadComponent: () => import('./features/dashboard/dashboard.component').then(m => m.DashboardComponent),
    canActivate: [authGuard]
  },
  {
    path: 'wizard/create',
    loadComponent: () => import('./features/wizard/wizard.component').then(m => m.WizardComponent),
    canActivate: [authGuard]
  },
  {
    path: 'dumps',
    loadComponent: () => import('./features/dumps/dump-manager.component').then(m => m.DumpManagerComponent),
    canActivate: [authGuard]
  },
  {
    path: 'comparison/:id',
    loadComponent: () => import('./features/comparison/comparison.component').then(m => m.ComparisonComponent),
    canActivate: [authGuard]
  },
  {
    path: 'execution/:id',
    loadComponent: () => import('./features/execution/execution.component').then(m => m.ExecutionComponent),
    canActivate: [authGuard]
  },
  {
    path: 'admin',
    loadComponent: () => import('./features/admin/admin.component').then(m => m.AdminComponent),
    canActivate: [authGuard]
  },
  { path: '**', redirectTo: 'auth/login' }
];
