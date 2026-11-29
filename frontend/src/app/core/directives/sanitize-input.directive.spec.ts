import { Component } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { SanitizeInputDirective } from './sanitize-input.directive';

@Component({
  standalone: true,
  imports: [ReactiveFormsModule, SanitizeInputDirective],
  template: `
    <input id="textInput" type="text" [formControl]="textCtrl" />
    <input id="passInput" type="password" [formControl]="passCtrl" />
    <textarea id="areaInput" [formControl]="areaCtrl"></textarea>
  `,
})
class TestHostComponent {
  textCtrl = new FormControl('');
  passCtrl = new FormControl('');
  areaCtrl = new FormControl('');
}

describe('SanitizeInputDirective', () => {
  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [TestHostComponent],
    }).compileComponents();
  });

  it('sanitizes text input and updates Reactive FormControl', () => {
    const fixture = TestBed.createComponent(TestHostComponent);
    fixture.detectChanges();

    const input: HTMLInputElement = fixture.nativeElement.querySelector('#textInput');
    input.value = '<script>alert(1)</script>clean_user';
    input.dispatchEvent(new Event('input'));
    fixture.detectChanges();

    expect(input.value).toBe('clean_user');
    expect(fixture.componentInstance.textCtrl.value).toBe('clean_user');
  });

  it('does not alter password inputs', () => {
    const fixture = TestBed.createComponent(TestHostComponent);
    fixture.detectChanges();

    const pass: HTMLInputElement = fixture.nativeElement.querySelector('#passInput');
    pass.value = 'My<Secret>Pass1!';
    pass.dispatchEvent(new Event('input'));
    fixture.detectChanges();

    expect(pass.value).toBe('My<Secret>Pass1!');
    expect(fixture.componentInstance.passCtrl.value).toBe('My<Secret>Pass1!');
  });

  it('sanitizes textarea while preserving newlines', () => {
    const fixture = TestBed.createComponent(TestHostComponent);
    fixture.detectChanges();

    const area: HTMLTextAreaElement = fixture.nativeElement.querySelector('#areaInput');
    area.value = 'Line 1\n<img src=x onerror=alert(1)>Line 2';
    area.dispatchEvent(new Event('input'));
    fixture.detectChanges();

    expect(area.value).toBe('Line 1\nLine 2');
    expect(fixture.componentInstance.areaCtrl.value).toBe('Line 1\nLine 2');
  });
});
