package com.apmosys.databaseComparison.auth;

import com.apmosys.databaseComparison.auth.entity.UserEntity;
import com.apmosys.databaseComparison.auth.security.JwtService;
import io.jsonwebtoken.Claims;
import org.junit.jupiter.api.Test;

import java.util.Optional;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class JwtServiceTest {

    private static final String SECRET = "dblens-super-secret-key-prod-2026";

    @Test
    void generateAndParseToken_PreservesSubjectUsernameAndRole() {
        JwtService jwtService = new JwtService(SECRET, 168);
        UserEntity user = UserEntity.builder()
                .id(42L)
                .username("alice")
                .email("alice@dblens.io")
                .role("engineer")
                .build();

        String token = jwtService.generateToken(user);
        Optional<Claims> parsed = jwtService.parseToken(token);

        assertTrue(parsed.isPresent(), "Token should be valid and parseable");
        assertEquals("42", parsed.get().getSubject());
        assertEquals("alice", parsed.get().get("username", String.class));
        assertEquals("engineer", parsed.get().get("role", String.class));
        assertEquals(Optional.of(42L), jwtService.extractUserId(parsed.get()));
    }

    @Test
    void parseToken_RejectsTamperedOrDifferentSecretToken() {
        JwtService issuer = new JwtService(SECRET, 168);
        JwtService verifierWithWrongSecret = new JwtService("another-different-secret-key-2026!!", 168);

        UserEntity user = UserEntity.builder()
                .id(1L)
                .username("admin")
                .email("admin@dblens.io")
                .role("admin")
                .build();

        String token = issuer.generateToken(user);

        assertTrue(verifierWithWrongSecret.parseToken(token).isEmpty(), "Token signed with different secret must fail");
        assertTrue(issuer.parseToken(token + "tampered").isEmpty(), "Tampered token must fail");
        assertTrue(issuer.parseToken("not-a-jwt").isEmpty(), "Malformed token must fail");
    }
}
