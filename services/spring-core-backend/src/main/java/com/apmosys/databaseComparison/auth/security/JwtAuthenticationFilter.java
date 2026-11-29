package com.apmosys.databaseComparison.auth.security;

import com.apmosys.databaseComparison.auth.entity.UserEntity;
import com.apmosys.databaseComparison.auth.repository.UserRepository;
import io.jsonwebtoken.Claims;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpHeaders;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.authentication.WebAuthenticationDetailsSource;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

import java.io.IOException;
import java.time.Instant;
import java.util.List;
import java.util.Locale;

/**
 * Extracts Bearer JWT tokens from incoming requests and populates Spring SecurityContext.
 */
@Component
@RequiredArgsConstructor
public class JwtAuthenticationFilter extends OncePerRequestFilter {

    private static final String BEARER_PREFIX = "Bearer ";

    private final TokenProvider tokenProvider;
    private final TokenBlacklistService tokenBlacklistService;
    private final UserRepository userRepository;

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain filterChain) throws ServletException, IOException {

        String authHeader = request.getHeader(HttpHeaders.AUTHORIZATION);
        if (authHeader == null || !authHeader.startsWith(BEARER_PREFIX)) {
            filterChain.doFilter(request, response);
            return;
        }

        String token = authHeader.substring(BEARER_PREFIX.length()).trim();
        if (token.isEmpty() || SecurityContextHolder.getContext().getAuthentication() != null) {
            filterChain.doFilter(request, response);
            return;
        }

        tokenProvider.parseToken(token)
                .filter(claims -> !isRevoked(claims))
                .flatMap(tokenProvider::extractUserId)
                .flatMap(userRepository::findById)
                .ifPresent(user -> authenticateUser(user, request));

        filterChain.doFilter(request, response);
    }

    private boolean isRevoked(Claims claims) {
        if (tokenBlacklistService.isTokenRevoked(claims.getId())) {
            return true;
        }
        Long userId = tokenProvider.extractUserId(claims).orElse(null);
        Long iatMs = claims.get("iat_ms", Long.class);
        Instant issuedAt = iatMs != null
                ? Instant.ofEpochMilli(iatMs)
                : (claims.getIssuedAt() != null ? claims.getIssuedAt().toInstant() : null);
        return tokenBlacklistService.isUserTokenRevoked(userId, issuedAt);
    }

    private void authenticateUser(UserEntity user, HttpServletRequest request) {
        String normalizedRole = (user.getRole() == null || user.getRole().isBlank())
                ? "USER"
                : user.getRole().trim().toUpperCase(Locale.ROOT);

        var authorities = List.of(new SimpleGrantedAuthority("ROLE_" + normalizedRole));
        var authentication = new UsernamePasswordAuthenticationToken(user, null, authorities);
        authentication.setDetails(new WebAuthenticationDetailsSource().buildDetails(request));
        SecurityContextHolder.getContext().setAuthentication(authentication);
    }
}
