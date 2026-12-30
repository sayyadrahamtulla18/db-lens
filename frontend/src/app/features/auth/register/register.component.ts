import { Component, inject, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { Router, RouterModule } from '@angular/router';
import { AuthService } from '../../../core/services/auth.service';
import { ThemeService } from '../../../core/services/theme.service';
import { SanitizeInputDirective } from '../../../core/directives/sanitize-input.directive';

@Component({
  selector: 'app-register',
  standalone: true,
  imports: [CommonModule, ReactiveFormsModule, RouterModule, SanitizeInputDirective],
  template: `
    <div class="auth-container">
      <div class="auth-brand-side">
        <div class="brand-badge">⚡ DB-Lens Suite</div>
        <h1>Create an Account</h1>
        <p>Start inspecting schemas, comparing cross-database datasets, and generating instant migration scripts.</p>
        <div class="features-list">
          <div class="feature-item">✔ Cross-Engine Compatibility (MySQL, Oracle, PG, MSSQL)</div>
          <div class="feature-item">✔ Real-Time Connection Pre-Flight Diagnostics</div>
          <div class="feature-item">✔ Safe Remediation Mode with Execution Logs</div>
        </div>
      </div>

      <div class="auth-form-side">
        <!-- Floating Theme Toggle in Top Right of Form Area -->
        <button type="button" class="btn-theme-toggle" (click)="themeService.toggleTheme()" [title]="themeService.isDark() ? 'Switch to Light Mode' : 'Switch to Dark Mode'">
          <span class="theme-icon">{{ themeService.isDark() ? '☀️' : '🌙' }}</span>
          <span>{{ themeService.isDark() ? 'Light Mode' : 'Dark Mode' }}</span>
        </button>

        <div class="form-wrapper">
          <h2>Get Started</h2>
          <p class="subtitle">Create a new local account to manage database projects.</p>

          <div *ngIf="errorMessage" class="alert-error">
            {{ errorMessage }}
          </div>

          <form [formGroup]="registerForm" (ngSubmit)="onSubmit()">
            <div class="form-group">
              <label for="username">Username</label>
              <input id="username" type="text" formControlName="username" placeholder="Enter username" maxlength="50" autocomplete="username">
              <span *ngIf="registerForm.get('username')?.touched && registerForm.get('username')?.invalid" class="field-error">
                Username must be at least 3 characters.
              </span>
            </div>

            <div class="form-group">
              <label for="email">Work Email</label>
              <input id="email" type="email" formControlName="email" placeholder="Enter work email" maxlength="255" autocomplete="email">
              <span *ngIf="registerForm.get('email')?.touched && registerForm.get('email')?.invalid" class="field-error">
                Please enter a valid email address.
              </span>
            </div>

            <div class="form-group">
              <label for="password">Password</label>
              <input id="password" type="password" formControlName="password" placeholder="At least 6 characters" maxlength="128" autocomplete="new-password">
              <span *ngIf="registerForm.get('password')?.touched && registerForm.get('password')?.invalid" class="field-error">
                Password must be at least 6 characters.
              </span>
            </div>

            <button type="submit" class="btn-submit" [disabled]="registerForm.invalid || isLoading">
              {{ isLoading ? 'Creating Account...' : 'Register' }}
            </button>
          </form>

          <div class="auth-footer">
            <span>Already have an account? </span>
            <a routerLink="/auth/login">Sign in</a>
          </div>
        </div>
      </div>
    </div>
  `,
  styles: [`
    .auth-container {
      display: flex;
      min-height: 100vh;
      background: var(--bg-main, #f8fafc);
      position: relative;
    }
    .auth-brand-side {
      flex: 1;
      background: linear-gradient(135deg, #1e3a8a 0%, #2563eb 100%);
      color: #ffffff;
      padding: clamp(2rem, 5vw, 5rem);
      display: flex;
      flex-direction: column;
      justify-content: center;
    }
    .brand-badge {
      display: inline-block;
      font-weight: 800;
      font-size: clamp(0.9rem, 0.4vw + 0.8rem, 1.25rem);
      background: rgba(255,255,255,0.15);
      padding: 6px 14px;
      border-radius: 9999px;
      margin-bottom: 2rem;
      align-self: flex-start;
    }
    .auth-brand-side h1 {
      font-size: clamp(1.8rem, 2vw + 1.2rem, 3.2rem);
      font-weight: 800;
      line-height: 1.2;
      margin-bottom: 1.5rem;
    }
    .auth-brand-side p {
      font-size: clamp(0.95rem, 0.4vw + 0.85rem, 1.3rem);
      line-height: 1.6;
      color: #bfdbfe;
      max-width: 550px;
      margin-bottom: 2.5rem;
    }
    .features-list {
      display: flex;
      flex-direction: column;
      gap: 0.85rem;
      font-weight: 600;
      color: #e0e7ff;
      font-size: clamp(0.9rem, 0.3vw + 0.8rem, 1.2rem);
    }
    .auth-form-side {
      flex: 1;
      display: flex;
      align-items: center;
      justify-content: center;
      padding: clamp(1.5rem, 4vw, 3.5rem);
      position: relative;
      background: var(--bg-main, #f8fafc);
      box-sizing: border-box;
    }
    .btn-theme-toggle {
      position: absolute;
      top: 1.5rem;
      right: 1.5rem;
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 6px 12px;
      border-radius: 9999px;
      border: 1px solid var(--border-light, #e2e8f0);
      background: var(--bg-card, #ffffff);
      color: var(--text-primary, #0f172a);
      font-size: 0.8rem;
      font-weight: 600;
      cursor: pointer;
      box-shadow: 0 1px 3px rgba(0,0,0,0.05);
      transition: all 0.2s ease;
      z-index: 10;
    }
    .btn-theme-toggle:hover {
      background: var(--bg-card-hover, #f8fafc);
      border-color: var(--border-subtle, #cbd5e1);
    }
    .form-wrapper {
      width: 100%;
      max-width: 440px;
      background: var(--bg-card, #ffffff);
      padding: clamp(1.5rem, 3vw, 2.5rem);
      border-radius: 16px;
      box-shadow: var(--card-shadow, 0 10px 25px -5px rgba(0, 0, 0, 0.08));
      border: 1px solid var(--border-light, #e2e8f0);
      box-sizing: border-box;
    }
    .form-wrapper h2 {
      margin: 0 0 0.5rem 0;
      font-size: clamp(1.3rem, 0.6vw + 1rem, 1.85rem);
      font-weight: 800;
      color: var(--text-primary, #0f172a);
    }
    .subtitle {
      color: var(--text-muted, #64748b);
      font-size: 0.875rem;
      margin-bottom: 1.75rem;
    }
    .alert-error {
      padding: 0.75rem 1rem;
      background: var(--danger-light, #fef2f2);
      border: 1px solid var(--danger-border, #fecaca);
      border-radius: 8px;
      color: var(--danger-text, #991b1b);
      font-size: 0.85rem;
      margin-bottom: 1.25rem;
    }
    .form-group {
      margin-bottom: 1.25rem;
    }
    .form-group label {
      display: block;
      font-size: 0.85rem;
      font-weight: 600;
      color: var(--text-secondary, #334155);
      margin-bottom: 0.4rem;
    }
    .form-group input {
      width: 100%;
      padding: 0.65rem 0.85rem;
      border-radius: 8px;
      border: 1px solid var(--border-light, #cbd5e1);
      background: var(--bg-input, #ffffff);
      color: var(--text-primary, #0f172a);
      font-size: 0.9rem;
      box-sizing: border-box;
      transition: all 0.15s ease;
    }
    .form-group input:focus {
      outline: none;
      border-color: var(--primary, #2563eb);
      box-shadow: 0 0 0 3px var(--primary-glow, rgba(37, 99, 235, 0.15));
    }
    .field-error {
      color: var(--danger, #ef4444);
      font-size: 0.75rem;
      margin-top: 0.25rem;
      display: block;
    }
    .btn-submit {
      width: 100%;
      padding: 0.75rem;
      border-radius: 8px;
      background: var(--primary, #2563eb);
      color: #ffffff;
      font-weight: 700;
      font-size: 0.95rem;
      border: none;
      cursor: pointer;
      margin-top: 0.5rem;
      transition: background 0.15s ease;
    }
    .btn-submit:hover:not(:disabled) {
      background: var(--primary-hover, #1d4ed8);
    }
    .btn-submit:disabled {
      opacity: 0.6;
      cursor: not-allowed;
    }
    .auth-footer {
      margin-top: 1.5rem;
      font-size: 0.85rem;
      text-align: center;
      color: var(--text-muted, #64748b);
    }
    .auth-footer a {
      color: var(--primary, #2563eb);
      font-weight: 600;
      text-decoration: none;
    }

    /* Tablet and Mobile Breakpoint (< 900px) */
    @media (max-width: 900px) {
      .auth-brand-side {
        display: none;
      }
      .auth-form-side {
        padding: clamp(1.25rem, 5vw, 2.5rem) 1rem;
      }
    }

    /* 2K / 4K / TV Displays (> 2200px) */
    @media (min-width: 2200px) {
      .form-wrapper {
        max-width: 600px;
        padding: 4rem;
        border-radius: 24px;
      }
      .form-group label {
        font-size: 1.15rem;
      }
      .form-group input {
        padding: 1rem 1.2rem;
        font-size: 1.15rem;
      }
      .btn-submit {
        padding: 1.15rem;
        font-size: 1.25rem;
      }
      .auth-footer {
        font-size: 1.1rem;
      }
    }
  `]
})
export class RegisterComponent implements OnInit {
  private fb = inject(FormBuilder);
  private authService = inject(AuthService);
  private router = inject(Router);
  themeService = inject(ThemeService);

  isLoading = false;
  errorMessage = '';

  registerForm = this.fb.group({
    username: ['', [Validators.required, Validators.minLength(3)]],
    email: ['', [Validators.required, Validators.email]],
    password: ['', [Validators.required, Validators.minLength(6)]]
  });

  ngOnInit(): void {
    if (this.authService.isAuthenticated()) {
      this.router.navigate(['/dashboard']);
    }
  }

  onSubmit(): void {
    if (this.registerForm.invalid) return;

    this.isLoading = true;
    this.errorMessage = '';

    const { username, email, password } = this.registerForm.value;

    this.authService.register({
      username: username!,
      email: email!,
      password: password!
    }).subscribe({
      next: () => {
        this.isLoading = false;
        this.router.navigate(['/dashboard']);
      },
      error: (err) => {
        this.isLoading = false;
        this.errorMessage = err.error?.detail || err.error?.message || 'Registration failed. User or email might already exist.';
      }
    });
  }
}
