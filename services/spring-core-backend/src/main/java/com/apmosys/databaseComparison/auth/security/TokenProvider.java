package com.apmosys.databaseComparison.auth.security;

import com.apmosys.databaseComparison.auth.entity.UserEntity;
import io.jsonwebtoken.Claims;

import java.util.Optional;

/**
 * Abstraction for issuing and validating authentication tokens (DIP).
 */
public interface TokenProvider {

    String generateToken(UserEntity user);

    Optional<Claims> parseToken(String token);

    Optional<Long> extractUserId(Claims claims);
}
