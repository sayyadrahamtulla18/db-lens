import {
  hasUnsafeHtmlPayload,
  sanitizeInputText,
  sanitizePayloadObject,
} from './input-sanitizer';

describe('input-sanitizer (VAPT XSS protection)', () => {
  it('strips script, iframe, svg, and style blocks', () => {
    expect(sanitizeInputText('<script>alert(1)</script>prod_db')).toBe('prod_db');
    expect(sanitizeInputText('<svg onload=alert(1)>test</svg>')).toBe('');
    expect(sanitizeInputText('<svg onload=alert(1)></svg>test')).toBe('test');
    expect(sanitizeInputText('<iframe src="https://evil.test"></iframe>safe')).toBe('safe');
  });

  it('defeats nested tag obfuscation', () => {
    expect(sanitizeInputText('<scr<script>ipt>alert(1)</scr</script>ipt>clean')).toBe('clean');
  });

  it('strips HTML tags, event handlers, and dangerous URI schemes', () => {
    expect(sanitizeInputText('<img src=x onerror=alert(1)>')).toBe('');
    expect(sanitizeInputText('javascript:alert(document.cookie)')).toBe('alert(document.cookie)');
    expect(sanitizeInputText('vbscript:msgbox(1)')).toBe('msgbox(1)');
    expect(sanitizeInputText('data:text/html,<script>alert(1)</script>')).toBe(',');
    expect(sanitizeInputText('hello onmouseover=steal() world')).toBe('hello steal() world');
  });

  it('strips null bytes and control characters while optionally allowing newlines in textareas', () => {
    expect(sanitizeInputText('db\u0000name\u0007')).toBe('dbname');
    expect(sanitizeInputText('line1\nline2', { allowNewlines: true })).toBe('line1\nline2');
    expect(sanitizeInputText('line1\nline2', { allowNewlines: false })).toBe('line1line2');
  });

  it('preserves legitimate database hosts, emails, and identifiers', () => {
    expect(sanitizeInputText('admin@dblens.io')).toBe('admin@dblens.io');
    expect(sanitizeInputText('192.168.1.10')).toBe('192.168.1.10');
    expect(sanitizeInputText('uat-prod_db_01')).toBe('uat-prod_db_01');
    expect(hasUnsafeHtmlPayload('admin@dblens.io')).toBeFalse();
    expect(hasUnsafeHtmlPayload('<b>bold</b>')).toBeTrue();
  });

  it('sanitizes nested payload objects while preserving password and sql keys', () => {
    const payload = {
      username: '<script>alert(1)</script>alice',
      password: 'P@ss<word>123!',
      nested: {
        client: '<img src=x onerror=alert(1)>Acme Corp',
        tags: ['finance', '<svg>bad</svg>audit'],
      },
      sql: 'SELECT * FROM users WHERE age < 30 AND score > 10;',
    };

    const sanitized = sanitizePayloadObject(payload);
    expect(sanitized.username).toBe('alice');
    expect(sanitized.password).toBe('P@ss<word>123!');
    expect(sanitized.nested.client).toBe('Acme Corp');
    expect(sanitized.nested.tags).toEqual(['finance', 'audit']);
    expect(sanitized.sql).toBe('SELECT * FROM users WHERE age < 30 AND score > 10;');
  });
});
