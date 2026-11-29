/**
 * VAPT-compliant client-side input sanitization utilities.
 * Uses an extensible rule pipeline (OCP) to strip XSS vectors, HTML tags,
 * dangerous URI schemes, event handlers, and control bytes.
 */

const CONTROL_CHARS_NO_NEWLINE = /[\u0000-\u001F\u007F]/g;
const CONTROL_CHARS_ALLOW_NEWLINE = /[\u0000-\u0008\u000B\u000C\u000E-\u001F\u007F]/g;

const MARKUP_SANITIZATION_RULES: ReadonlyArray<RegExp> = [
  /<(script|style|iframe|object|embed|svg|math|applet|form)\b[^>]*>[\s\S]*?<\/\1>/gi,
  /<\/?[a-zA-Z!/?][^>]*>/g,
  /(?:javascript|vbscript)\s*:|data\s*:\s*text\/html/gi,
  /\bon[a-z]+\s*=/gi,
];

export const DEFAULT_SKIP_SANITIZE_KEYS = new Set<string>([
  'password',
  'hashed_password',
  'sql',
  'statements',
  'migration_sql',
  'query',
  'content',
]);

export interface SanitizeOptions {
  allowNewlines?: boolean;
}

/**
 * Sanitizes a user-entered string by iteratively applying markup sanitization rules
 * until the output stabilizes, defeating nested obfuscation payloads.
 */
export function sanitizeInputText(value: string, options: SanitizeOptions = {}): string {
  if (!value) {
    return value;
  }

  const controlRegex = options.allowNewlines
    ? CONTROL_CHARS_ALLOW_NEWLINE
    : CONTROL_CHARS_NO_NEWLINE;

  let cleaned = value.replace(controlRegex, '');
  let previous: string;

  do {
    previous = cleaned;
    for (const rule of MARKUP_SANITIZATION_RULES) {
      cleaned = cleaned.replace(rule, '');
    }
  } while (cleaned !== previous);

  return cleaned;
}

/**
 * Returns true if the input contains HTML tags, script blocks, or XSS URI/event patterns.
 */
export function hasUnsafeHtmlPayload(value: string): boolean {
  return Boolean(value) && sanitizeInputText(value, { allowNewlines: true }) !== value;
}

/**
 * Recursively sanitizes string properties in a JSON request payload,
 * skipping sensitive/raw keys such as passwords and SQL statements.
 */
export function sanitizePayloadObject<T>(
  value: T,
  skipKeys: Set<string> = DEFAULT_SKIP_SANITIZE_KEYS
): T {
  if (typeof value === 'string') {
    return sanitizeInputText(value, { allowNewlines: true }) as unknown as T;
  }

  if (Array.isArray(value)) {
    return value.map((item) => sanitizePayloadObject(item, skipKeys)) as unknown as T;
  }

  if (isPlainObject(value)) {
    const result: Record<string, unknown> = {};
    for (const [key, propValue] of Object.entries(value)) {
      result[key] = skipKeys.has(key)
        ? propValue
        : sanitizePayloadObject(propValue, skipKeys);
    }
    return result as T;
  }

  return value;
}

function isPlainObject(value: unknown): value is Record<string, unknown> {
  return (
    value !== null &&
    typeof value === 'object' &&
    Object.getPrototypeOf(value) === Object.prototype
  );
}
