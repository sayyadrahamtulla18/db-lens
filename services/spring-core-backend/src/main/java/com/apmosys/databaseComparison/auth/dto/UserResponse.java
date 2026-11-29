package com.apmosys.databaseComparison.auth.dto;

import com.apmosys.databaseComparison.auth.entity.UserEntity;
import com.fasterxml.jackson.annotation.JsonProperty;

public record UserResponse(
    Long id,
    String username,
    String email,
    String role,

    @JsonProperty("created_at")
    String createdAt,

    @JsonProperty("project_count")
    long projectCount,

    @JsonProperty("scan_count")
    long scanCount
) {
    public static UserResponse fromEntity(UserEntity entity) {
        return new UserResponse(
            entity.getId(),
            entity.getUsername(),
            entity.getEmail(),
            entity.getRole() != null ? entity.getRole() : "user",
            entity.getCreatedAt() != null ? entity.getCreatedAt().toString() : null,
            0L,
            0L
        );
    }
}
