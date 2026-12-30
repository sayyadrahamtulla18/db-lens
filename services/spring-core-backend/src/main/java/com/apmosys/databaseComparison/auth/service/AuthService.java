package com.apmosys.databaseComparison.auth.service;

import com.apmosys.databaseComparison.auth.dto.AuthResponse;
import com.apmosys.databaseComparison.auth.dto.LoginRequest;
import com.apmosys.databaseComparison.auth.dto.RegisterRequest;
import com.apmosys.databaseComparison.auth.dto.UserResponse;
import com.apmosys.databaseComparison.auth.entity.UserEntity;
import com.apmosys.databaseComparison.auth.entity.UserRole;
import com.apmosys.databaseComparison.auth.repository.UserRepository;
import com.apmosys.databaseComparison.auth.security.LoginRateLimiter;
import com.apmosys.databaseComparison.auth.security.TokenBlacklistService;
import com.apmosys.databaseComparison.auth.security.TokenProvider;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

import java.time.Instant;
import java.util.List;

/**
 * Handles user registration, credential authentication with brute-force protection, and logout revocation (SRP).
 */
@Service
@RequiredArgsConstructor
public class AuthService {

    private final UserRepository userRepository;
    private final PasswordEncoder passwordEncoder;
    private final TokenProvider tokenProvider;
    private final LoginRateLimiter loginRateLimiter;
    private final TokenBlacklistService tokenBlacklistService;

    @Transactional
    public AuthResponse register(RegisterRequest req) {
        String username = req.username().trim();
        String email = req.email().trim();

        if (userRepository.existsByUsernameOrEmail(username, email)) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Username or email already registered");
        }

        UserEntity user = UserEntity.builder()
                .username(username)
                .email(email)
                .hashedPassword(passwordEncoder.encode(req.password()))
                .role(UserRole.USER.value())
                .build();

        UserEntity saved = userRepository.save(user);
        String token = tokenProvider.generateToken(saved);
        return AuthResponse.bearer(token, UserResponse.fromEntity(saved));
    }

    @Transactional(readOnly = true)
    public AuthResponse login(LoginRequest req, String clientIp) {
        String identifier = req.resolveIdentifier();
        if (identifier.isEmpty()) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Username or email is required");
        }

        loginRateLimiter.checkAndRecordAttempt(clientIp, identifier);

        UserEntity user = userRepository.findByUsernameOrEmail(identifier, identifier).orElse(null);
        if (user == null || !passwordEncoder.matches(req.password(), user.getHashedPassword())) {
            loginRateLimiter.recordFailure(clientIp);
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Incorrect username or password");
        }

        loginRateLimiter.reset(clientIp, identifier);
        String token = tokenProvider.generateToken(user);
        return AuthResponse.bearer(token, UserResponse.fromEntity(user));
    }

    public void logout(String authorizationHeader) {
        if (authorizationHeader == null || !authorizationHeader.startsWith("Bearer ")) {
            return;
        }
        String token = authorizationHeader.substring("Bearer ".length()).trim();
        tokenProvider.parseToken(token).ifPresent(claims -> {
            Instant exp = claims.getExpiration() != null ? claims.getExpiration().toInstant() : null;
            tokenBlacklistService.revokeToken(claims.getId(), exp);
        });
    }

    @Transactional(readOnly = true)
    public List<UserResponse> searchUsers(String query) {
        String q = query != null ? query.trim() : "";
        List<UserEntity> matches = q.isEmpty()
                ? userRepository.findAll().stream().limit(20).toList()
                : userRepository.findTop20ByUsernameContainingIgnoreCaseOrEmailContainingIgnoreCaseOrderByUsernameAsc(q, q);
        return matches.stream().map(UserResponse::fromEntity).toList();
    }
}
