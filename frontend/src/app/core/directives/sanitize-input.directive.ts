import { Directive, ElementRef, HostListener, Optional, Self } from '@angular/core';
import { NgControl } from '@angular/forms';
import { sanitizeInputText } from '../security/input-sanitizer';

/**
 * Automatically sanitizes HTML text inputs and textareas on user input and blur
 * to prevent XSS and HTML injection payloads from entering the DOM or form models.
 */
@Directive({
  selector:
    'input:not([type=password]):not([type=checkbox]):not([type=radio]):not([type=number]):not([type=file]), textarea',
  standalone: true,
})
export class SanitizeInputDirective {
  constructor(
    private readonly el: ElementRef<HTMLInputElement | HTMLTextAreaElement>,
    @Optional() @Self() private readonly ngControl?: NgControl
  ) {}

  @HostListener('input')
  onInput(): void {
    this.sanitizeElement();
  }

  @HostListener('blur')
  onBlur(): void {
    this.sanitizeElement();
  }

  private sanitizeElement(): void {
    const nativeEl = this.el.nativeElement;
    const raw = nativeEl.value;
    if (!raw) {
      return;
    }

    const allowNewlines = nativeEl.tagName === 'TEXTAREA';
    const sanitized = sanitizeInputText(raw, { allowNewlines });

    if (sanitized !== raw) {
      nativeEl.value = sanitized;
      if (this.ngControl?.control) {
        this.ngControl.control.setValue(sanitized, { emitEvent: true });
      }
    }
  }
}
