import { Injectable, signal } from '@angular/core';

@Injectable({
  providedIn: 'root'
})
export class SidebarService {
  // Mobile drawer open state
  isOpen = signal<boolean>(false);

  // Desktop collapsible rail state
  isCollapsed = signal<boolean>(this.getInitialCollapsedState());

  private getInitialCollapsedState(): boolean {
    if (typeof localStorage === 'undefined') return false;
    return localStorage.getItem('dblens_sidebar_collapsed') === 'true';
  }

  toggleCollapse(): void {
    this.isCollapsed.update(val => {
      const next = !val;
      if (typeof localStorage !== 'undefined') {
        localStorage.setItem('dblens_sidebar_collapsed', String(next));
      }
      return next;
    });
  }

  toggle(): void {
    if (typeof window !== 'undefined' && window.innerWidth >= 1024) {
      this.toggleCollapse();
    } else {
      this.isOpen.update(val => !val);
    }
  }

  close(): void {
    this.isOpen.set(false);
  }

  open(): void {
    this.isOpen.set(true);
  }
}

