package com.apmosys.databaseComparison.auth.dto;

import com.fasterxml.jackson.annotation.JsonProperty;
import jakarta.validation.constraints.NotBlank;

public record LoginRequest(
    @JsonProperty("username_or_email")
    String usernameOrEmail,

    String username,

    String email,

    @NotBlank(message = "Password is required")
    String password
) {
    /**
     * Resolves the login identifier from username_or_email, username, or email.
     */
    public String resolveIdentifier() {
        if (usernameOrEmail != null && !usernameOrEmail.isBlank()) {
            return usernameOrEmail.trim();
        }
        if (username != null && !username.isBlank()) {
            return username.trim();
        }
        if (email != null && !email.isBlank()) {
            return email.trim();
        }
        return "";
    }
}
