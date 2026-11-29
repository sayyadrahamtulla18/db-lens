package com.apmosys.databaseComparison.auth.security;

import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Service;

import java.time.Duration;
import java.time.Instant;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

/**
 * Stores revoked JWT IDs (jti) and per-user revocation timestamps in Redis
 * with automatic in-memory fallback when Redis is unavailable.
 */
@Service
@Slf4j
public class RedisTokenBlacklistService implements TokenBlacklistService {

    private static final String JTI_PREFIX = "auth:jwt_blacklist:";
    private static final String USER_REVOKED_PREFIX = "auth:user_revoked_at:";

    private final StringRedisTemplate redisTemplate;
    private final long tokenExpirationHours;
    private final Map<String, Instant> fallbackJtiStore = new ConcurrentHashMap<>();
    private final Map<Long, Long> fallbackUserRevokedStore = new ConcurrentHashMap<>();

    public RedisTokenBlacklistService(
            ObjectProvider<StringRedisTemplate> redisTemplateProvider,
            @Value("${dblens.jwt.expiration-hours:168}") long tokenExpirationHours) {
        this.redisTemplate = redisTemplateProvider.getIfAvailable();
        this.tokenExpirationHours = tokenExpirationHours;
    }

    @Override
    public void revokeToken(String jti, Instant expiresAt) {
        if (jti == null || jti.isBlank()) {
            return;
        }
        Instant effectiveExpiry = expiresAt != null ? expiresAt : Instant.now().plusSeconds(3600);
        long ttlSeconds = Math.max(1L, Duration.between(Instant.now(), effectiveExpiry).getSeconds());

        fallbackJtiStore.put(jti, effectiveExpiry);
        if (redisTemplate != null) {
            try {
                redisTemplate.opsForValue().set(JTI_PREFIX + jti, "1", Duration.ofSeconds(ttlSeconds));
            } catch (Exception ex) {
                log.debug("Redis unavailable for JWT jti blacklist: {}", ex.getMessage());
            }
        }
    }

    @Override
    public boolean isTokenRevoked(String jti) {
        if (jti == null || jti.isBlank()) {
            return false;
        }
        if (redisTemplate != null) {
            try {
                if (Boolean.TRUE.equals(redisTemplate.hasKey(JTI_PREFIX + jti))) {
                    return true;
                }
            } catch (Exception ex) {
                log.debug("Redis unavailable for JWT jti check: {}", ex.getMessage());
            }
        }
        Instant exp = fallbackJtiStore.get(jti);
        if (exp == null) {
            return false;
        }
        if (exp.isBefore(Instant.now())) {
            fallbackJtiStore.remove(jti);
            return false;
        }
        return true;
    }

    @Override
    public void revokeAllUserTokens(Long userId) {
        if (userId == null) {
            return;
        }
        long revokedAtMillis = Instant.now().toEpochMilli();
        fallbackUserRevokedStore.put(userId, revokedAtMillis);

        if (redisTemplate != null) {
            try {
                redisTemplate.opsForValue().set(
                        USER_REVOKED_PREFIX + userId,
                        String.valueOf(revokedAtMillis),
                        Duration.ofHours(tokenExpirationHours));
            } catch (Exception ex) {
                log.debug("Redis unavailable for user token revocation: {}", ex.getMessage());
            }
        }
    }

    @Override
    public boolean isUserTokenRevoked(Long userId, Instant issuedAt) {
        if (userId == null || issuedAt == null) {
            return false;
        }
        Long revokedAtMillis = getUserRevokedAtMillis(userId);
        return revokedAtMillis != null && issuedAt.toEpochMilli() <= revokedAtMillis;
    }

    private Long getUserRevokedAtMillis(Long userId) {
        if (redisTemplate != null) {
            try {
                String val = redisTemplate.opsForValue().get(USER_REVOKED_PREFIX + userId);
                if (val != null) {
                    return Long.parseLong(val);
                }
            } catch (Exception ex) {
                log.debug("Redis unavailable for user revocation check: {}", ex.getMessage());
            }
        }
        return fallbackUserRevokedStore.get(userId);
    }
}
