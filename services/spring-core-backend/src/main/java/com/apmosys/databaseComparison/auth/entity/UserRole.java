package com.apmosys.databaseComparison.auth.entity;

import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

import java.util.Arrays;
import java.util.Locale;

/**
 * Canonical RBAC roles supported across DB-Lens.
 */
public enum UserRole {
    ADMIN("admin"),
    ENGINEER("engineer"),
    ANALYST("analyst"),
    AUDITOR("auditor"),
    USER("user");

    private final String value;

    UserRole(String value) {
        this.value = value;
    }

    public String value() {
        return value;
    }

    public String authorityName() {
        return "ROLE_" + name();
    }

    public static UserRole fromValue(String rawRole) {
        if (rawRole == null || rawRole.isBlank()) {
            return USER;
        }
        String normalized = rawRole.trim().toLowerCase(Locale.ROOT);
        return Arrays.stream(values())
                .filter(role -> role.value.equals(normalized))
                .findFirst()
                .orElseThrow(() -> new ResponseStatusException(
                        HttpStatus.BAD_REQUEST,
                        "Invalid role '" + rawRole + "'. Permitted roles: admin, analyst, auditor, engineer, user"));
    }
}
