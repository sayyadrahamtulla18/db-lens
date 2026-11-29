package com.apmosys.databaseComparison.auth.security;

import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

import java.time.Instant;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

/**
 * Tracks failed login attempts per IP + identifier in Redis (with automatic in-memory fallback
 * when Redis is unavailable) to block brute-force credential stuffing attacks.
 *
 * <p>The per-identifier counter is incremented atomically before the password is checked, which
 * closes the check-then-act race that allowed concurrent attempts to slip past the threshold.
 * The per-IP spray counter only counts failures, so a successful login cannot reset it.</p>
 */
@Service
@Slf4j
public class RedisLoginRateLimiter implements LoginRateLimiter {

    private static final String KEY_PREFIX = "auth:login_fail:";

    /**
     * Increments the identifier counter, installs its TTL, and reads the current per-IP
     * failure count in one atomic operation. The TTL check also repairs legacy keys that
     * were created without an expiry.
     */
    private static final String CHECK_AND_RECORD_SCRIPT = """
            local identifierCount = redis.call('INCR', KEYS[1])
            if identifierCount == 1 or redis.call('TTL', KEYS[1]) < 0 then
                redis.call('EXPIRE', KEYS[1], ARGV[1])
            end
            local ipCount = tonumber(redis.call('GET', KEYS[2]) or '0')
            if ipCount > 0 and redis.call('TTL', KEYS[2]) < 0 then
                redis.call('EXPIRE', KEYS[2], ARGV[1])
            end
            return tostring(identifierCount) .. ':' .. tostring(ipCount)
            """;

    private static final String RECORD_FAILURE_SCRIPT = """
            local ipCount = redis.call('INCR', KEYS[1])
            if ipCount == 1 or redis.call('TTL', KEYS[1]) < 0 then
                redis.call('EXPIRE', KEYS[1], ARGV[1])
            end
            return ipCount
            """;

    private static final DefaultRedisScript<String> CHECK_AND_RECORD =
            new DefaultRedisScript<>(CHECK_AND_RECORD_SCRIPT, String.class);
    private static final DefaultRedisScript<Long> RECORD_FAILURE =
            new DefaultRedisScript<>(RECORD_FAILURE_SCRIPT, Long.class);

    private final StringRedisTemplate redisTemplate;
    private final int maxAttempts;
    private final int maxAttemptsPerIp;
    private final long windowSeconds;
    private final int fallbackCapacity;
    private final Map<String, AttemptWindow> fallbackStore = new ConcurrentHashMap<>();
    private final Object fallbackLock = new Object();

    public RedisLoginRateLimiter(
            ObjectProvider<StringRedisTemplate> redisTemplateProvider,
            @Value("${dblens.security.login-max-attempts:5}") int maxAttempts,
            @Value("${dblens.security.login-max-attempts-per-ip:20}") int maxAttemptsPerIp,
            @Value("${dblens.security.login-window-seconds:300}") long windowSeconds,
            @Value("${dblens.security.rate-limit-fallback-capacity:10000}") int fallbackCapacity) {
        this.redisTemplate = redisTemplateProvider.getIfAvailable();
        this.maxAttempts = Math.max(1, maxAttempts);
        this.maxAttemptsPerIp = Math.max(1, maxAttemptsPerIp);
        this.windowSeconds = Math.max(1, windowSeconds);
        this.fallbackCapacity = Math.max(1, fallbackCapacity);
    }

    @Override
    public void checkAndRecordAttempt(String clientIp, String identifier) {
        String identifierKey = buildIdentifierKey(clientIp, identifier);
        String ipKey = buildIpKey(clientIp);
        long[] counts = incrementIdentifierAndReadIp(identifierKey, ipKey);

        if (counts[0] > maxAttempts || counts[1] >= maxAttemptsPerIp) {
            throw new ResponseStatusException(
                    HttpStatus.TOO_MANY_REQUESTS,
                    "Too many failed login attempts. Please try again later.");
        }
    }

    @Override
    public void recordFailure(String clientIp) {
        String ipKey = buildIpKey(clientIp);
        incrementIpFailures(ipKey);
    }

    @Override
    public void reset(String clientIp, String identifier) {
        String identifierKey = buildIdentifierKey(clientIp, identifier);

        synchronized (fallbackLock) {
            fallbackStore.remove(identifierKey);
        }

        if (redisTemplate != null) {
            try {
                redisTemplate.delete(identifierKey);
            } catch (Exception ex) {
                log.debug("Redis unavailable for rate-limit reset: {}", ex.getMessage());
            }
        }
    }

    private long[] incrementIdentifierAndReadIp(String identifierKey, String ipKey) {
        if (redisTemplate != null) {
            try {
                String result = redisTemplate.execute(
                        CHECK_AND_RECORD, List.of(identifierKey, ipKey), String.valueOf(windowSeconds));
                if (result != null) {
                    String[] parts = result.split(":", 2);
                    if (parts.length == 2) {
                        return new long[]{Long.parseLong(parts[0]), Long.parseLong(parts[1])};
                    }
                }
            } catch (Exception ex) {
                log.debug("Redis unavailable for rate limiting, using in-memory fallback: {}",
                        ex.getMessage());
            }
        }

        Instant now = Instant.now();
        synchronized (fallbackLock) {
            pruneFallback(now);
            long identifierCount = incrementFallback(identifierKey, now);
            long ipCount = currentFallbackCount(ipKey, now);
            return new long[]{identifierCount, ipCount};
        }
    }

    private void incrementIpFailures(String ipKey) {
        if (redisTemplate != null) {
            try {
                Long count = redisTemplate.execute(
                        RECORD_FAILURE, List.of(ipKey), String.valueOf(windowSeconds));
                if (count != null) {
                    return;
                }
            } catch (Exception ex) {
                log.debug("Redis unavailable while recording login failure: {}", ex.getMessage());
            }
        }

        Instant now = Instant.now();
        synchronized (fallbackLock) {
            pruneFallback(now);
            incrementFallback(ipKey, now);
        }
    }

    private long incrementFallback(String key, Instant now) {
        AttemptWindow updated = fallbackStore.compute(key, (k, existing) -> {
            if (existing == null || !existing.expiresAt().isAfter(now)) {
                return new AttemptWindow(1L, now.plusSeconds(windowSeconds));
            }
            return new AttemptWindow(existing.count() + 1L, existing.expiresAt());
        });
        return updated.count();
    }

    private long currentFallbackCount(String key, Instant now) {
        AttemptWindow window = fallbackStore.get(key);
        if (window == null || !window.expiresAt().isAfter(now)) {
            return 0L;
        }
        return window.count();
    }

    /**
     * Keeps the fallback map bounded even when many distinct clients appear.
     * Must be called while holding {@link #fallbackLock}.
     */
    private void pruneFallback(Instant now) {
        if (fallbackStore.size() < fallbackCapacity) {
            return;
        }
        fallbackStore.entrySet().removeIf(entry -> !entry.getValue().expiresAt().isAfter(now));
        while (fallbackStore.size() >= fallbackCapacity) {
            String victim = fallbackStore.keySet().stream().findFirst().orElse(null);
            if (victim == null) {
                return;
            }
            fallbackStore.remove(victim);
        }
    }

    private String buildIdentifierKey(String clientIp, String identifier) {
        String safeId = identifier == null ? "" : identifier.trim().toLowerCase(Locale.ROOT);
        if (safeId.length() > 128) {
            safeId = safeId.substring(0, 128);
        }
        // Hash tag keeps both login counters in the same Redis Cluster slot.
        return KEY_PREFIX + "{" + sanitizeIp(clientIp) + "}:" + safeId;
    }

    private String buildIpKey(String clientIp) {
        return KEY_PREFIX + "{" + sanitizeIp(clientIp) + "}:ip";
    }

    private String sanitizeIp(String clientIp) {
        if (clientIp == null || clientIp.isBlank()) {
            return "unknown";
        }
        String trimmed = clientIp.trim();
        return trimmed.length() > 64 ? trimmed.substring(0, 64) : trimmed;
    }

    private record AttemptWindow(long count, Instant expiresAt) {}
}
