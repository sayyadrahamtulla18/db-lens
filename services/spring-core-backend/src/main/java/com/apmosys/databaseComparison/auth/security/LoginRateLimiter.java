package com.apmosys.databaseComparison.auth.security;

/**
 * Brute-force protection contract for authentication endpoints (DIP).
 */
public interface LoginRateLimiter {

    /**
     * Atomically records a login attempt and rejects it when the per-identifier or
     * per-IP threshold is exceeded.
     */
    void checkAndRecordAttempt(String clientIp, String identifier);

    /**
     * Records a failed password check against the per-IP spray counter.
     */
    void recordFailure(String clientIp);

    /**
     * Clears the per-identifier counter after a successful login.
     */
    void reset(String clientIp, String identifier);
}
