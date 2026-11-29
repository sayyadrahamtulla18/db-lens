import { HttpInterceptorFn } from '@angular/common/http';
import { sanitizePayloadObject } from '../security/input-sanitizer';

/**
 * Defense-in-depth HTTP interceptor that sanitizes outgoing JSON bodies
 * before they reach backend APIs.
 */
export const sanitizeInterceptor: HttpInterceptorFn = (req, next) => {
  if (
    req.body &&
    typeof req.body === 'object' &&
    !(req.body instanceof FormData) &&
    !(req.body instanceof Blob)
  ) {
    const sanitizedBody = sanitizePayloadObject(req.body);
    return next(req.clone({ body: sanitizedBody }));
  }
  return next(req);
};
