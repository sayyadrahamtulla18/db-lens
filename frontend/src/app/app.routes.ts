import { Routes } from '@angular/router';
import { authGuard, permissionGuard } from './core/guards/auth.guard';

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
    canActivate: [authGuard, permissionGuard],
    data: { permissions: ['dashboard'] }
  },
  {
    path: 'wizard/create',
    loadComponent: () => import('./features/wizard/wizard.component').then(m => m.WizardComponent),
    canActivate: [authGuard, permissionGuard],
    data: { permissions: ['wizard'] }
  },
  {
    path: 'dumps',
    loadComponent: () => import('./features/dumps/dump-manager.component').then(m => m.DumpManagerComponent),
    canActivate: [authGuard, permissionGuard],
    data: { permissions: ['dumps'] }
  },
  {
    path: 'dumps/import',
    loadComponent: () => import('./features/dumps/dump-import.component').then(m => m.DumpImportComponent),
    canActivate: [authGuard, permissionGuard],
    data: { permissions: ['dump_import'] }
  },
  {
    path: 'comparison/:id',
    loadComponent: () => import('./features/comparison/comparison.component').then(m => m.ComparisonComponent),
    canActivate: [authGuard, permissionGuard],
    data: { permissions: ['comparison'] }
  },
  {
    path: 'execution/:id',
    loadComponent: () => import('./features/execution/execution.component').then(m => m.ExecutionComponent),
    canActivate: [authGuard, permissionGuard],
    data: { permissions: ['execution', 'execution_history'] }
  },
  {
    path: 'admin',
    loadComponent: () => import('./features/admin/admin.component').then(m => m.AdminComponent),
    canActivate: [authGuard, permissionGuard],
    data: { permissions: ['admin'] }
  },
  {
    path: 'chat',
    loadComponent: () => import('./features/chat/chat-page.component').then(m => m.ChatPageComponent),
    canActivate: [authGuard]
  },
  { path: '**', redirectTo: 'auth/login' }
];
