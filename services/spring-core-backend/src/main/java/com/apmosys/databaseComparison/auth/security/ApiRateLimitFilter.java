package com.apmosys.databaseComparison.auth.security;

import tools.jackson.databind.ObjectMapper;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

import java.io.IOException;
import java.time.Duration;
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.TimeUnit;

/**
 * Global per-IP API rate limiting filter backed by Redis with an automatic in-memory fallback.
 */
@Component
@Slf4j
public class ApiRateLimitFilter extends OncePerRequestFilter {

    private static final String KEY_PREFIX = "api:rate_limit:";

    /**
     * Increments the counter and installs the window TTL in one atomic operation.
     * The TTL check also repairs legacy keys that were created without an expiry.
     */
    private static final String INCREMENT_SCRIPT = """
            local count = redis.call('INCR', KEYS[1])
            if count == 1 or redis.call('TTL', KEYS[1]) < 0 then
                redis.call('EXPIRE', KEYS[1], ARGV[1])
            end
            return count
            """;

    private static final DefaultRedisScript<Long> INCREMENT =
            new DefaultRedisScript<>(INCREMENT_SCRIPT, Long.class);

    private final StringRedisTemplate redisTemplate;
    private final ObjectMapper objectMapper;
    private final ClientIpResolver clientIpResolver;
    private final int maxRequests;
    private final long windowSeconds;
    private final int fallbackCapacity;
    private final Map<String, RateWindow> fallbackStore = new ConcurrentHashMap<>();
    private final Object fallbackLock = new Object();

    public ApiRateLimitFilter(
            ObjectProvider<StringRedisTemplate> redisTemplateProvider,
            ObjectMapper objectMapper,
            ClientIpResolver clientIpResolver,
            @Value("${dblens.security.api-rate-limit-requests:120}") int maxRequests,
            @Value("${dblens.security.api-rate-limit-window-seconds:60}") long windowSeconds,
            @Value("${dblens.security.rate-limit-fallback-capacity:10000}") int fallbackCapacity) {
        this.redisTemplate = redisTemplateProvider.getIfAvailable();
        this.objectMapper = objectMapper;
        this.clientIpResolver = clientIpResolver;
        this.maxRequests = Math.max(1, maxRequests);
        this.windowSeconds = Math.max(1, windowSeconds);
        this.fallbackCapacity = Math.max(1, fallbackCapacity);
    }

    @Override
    protected boolean shouldNotFilter(HttpServletRequest request) {
        String path = request.getRequestURI();
        return HttpMethod.OPTIONS.matches(request.getMethod())
                || path == null
                || !(path.startsWith("/api/") || path.startsWith("/actuator/"));
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain filterChain) throws ServletException, IOException {

        String clientIp = clientIpResolver.resolve(request);
        String key = KEY_PREFIX + clientIp;
        long currentCount = incrementAndGet(key);
        long remaining = Math.max(0L, maxRequests - currentCount);

        response.setHeader("X-RateLimit-Limit", String.valueOf(maxRequests));
        response.setHeader("X-RateLimit-Remaining", String.valueOf(remaining));

        if (currentCount > maxRequests) {
            response.setHeader("Retry-After", String.valueOf(retryAfterSeconds(key)));
            response.setStatus(HttpStatus.TOO_MANY_REQUESTS.value());
            response.setContentType(MediaType.APPLICATION_JSON_VALUE);

            Map<String, Object> body = new LinkedHashMap<>();
            body.put("timestamp", Instant.now().toString());
            body.put("status", HttpStatus.TOO_MANY_REQUESTS.value());
            body.put("error", HttpStatus.TOO_MANY_REQUESTS.getReasonPhrase());
            body.put("detail", "API rate limit exceeded. Please slow down.");
            body.put("message", "API rate limit exceeded. Please slow down.");
            objectMapper.writeValue(response.getOutputStream(), body);
            return;
        }

        filterChain.doFilter(request, response);
    }

    private long incrementAndGet(String key) {
        if (redisTemplate != null) {
            try {
                Long count = redisTemplate.execute(
                        INCREMENT, List.of(key), String.valueOf(windowSeconds));
                if (count != null) {
                    return count;
                }
            } catch (Exception ex) {
                log.debug("Redis unavailable for API rate limit, using in-memory fallback: {}",
                        ex.getMessage());
            }
        }

        Instant now = Instant.now();
        synchronized (fallbackLock) {
            pruneFallback(now);
            RateWindow updated = fallbackStore.compute(key, (k, existing) -> {
                if (existing == null || !existing.expiresAt().isAfter(now)) {
                    return new RateWindow(1L, now.plusSeconds(windowSeconds));
                }
                return new RateWindow(existing.count() + 1L, existing.expiresAt());
            });
            return updated.count();
        }
    }

    private long retryAfterSeconds(String key) {
        if (redisTemplate != null) {
            try {
                Long ttl = redisTemplate.getExpire(key, TimeUnit.SECONDS);
                if (ttl != null && ttl > 0) {
                    return ttl;
                }
            } catch (Exception ex) {
                log.debug("Redis unavailable while reading rate-limit TTL: {}", ex.getMessage());
            }
        }

        RateWindow window = fallbackStore.get(key);
        if (window != null) {
            long ttl = Duration.between(Instant.now(), window.expiresAt()).getSeconds();
            return Math.max(1L, ttl);
        }
        return windowSeconds;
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

    private record RateWindow(long count, Instant expiresAt) {}
}
