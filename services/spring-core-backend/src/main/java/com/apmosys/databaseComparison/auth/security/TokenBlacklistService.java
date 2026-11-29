package com.apmosys.databaseComparison.auth.security;

import java.time.Instant;

/**
 * Contract for immediate JWT revocation on logout or RBAC role changes (DIP).
 */
public interface TokenBlacklistService {

    void revokeToken(String jti, Instant expiresAt);

    boolean isTokenRevoked(String jti);

    void revokeAllUserTokens(Long userId);

    boolean isUserTokenRevoked(Long userId, Instant issuedAt);
}
