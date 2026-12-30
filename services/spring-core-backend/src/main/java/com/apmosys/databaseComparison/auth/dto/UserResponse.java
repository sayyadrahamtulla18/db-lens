package com.apmosys.databaseComparison.auth.dto;

import com.apmosys.databaseComparison.auth.entity.UserEntity;
import com.fasterxml.jackson.annotation.JsonProperty;
import tools.jackson.core.type.TypeReference;
import tools.jackson.databind.ObjectMapper;

import java.util.Collections;
import java.util.List;

public record UserResponse(
    Long id,
    String username,
    String email,
    String role,

    @JsonProperty("custom_permissions")
    List<String> customPermissions,

    @JsonProperty("allowed_project_ids")
    List<Long> allowedProjectIds,

    @JsonProperty("display_name")
    String displayName,

    @JsonProperty("avatar_url")
    String avatarUrl,

    @JsonProperty("created_at")
    String createdAt,

    @JsonProperty("project_count")
    long projectCount,

    @JsonProperty("scan_count")
    long scanCount
) {
    private static final ObjectMapper MAPPER = new ObjectMapper();

    public static UserResponse fromEntity(UserEntity entity) {
        return new UserResponse(
            entity.getId(),
            entity.getUsername(),
            entity.getEmail(),
            entity.getRole() != null ? entity.getRole() : "user",
            parseList(entity.getCustomPermissions(), new TypeReference<List<String>>() {}),
            parseList(entity.getAllowedProjectIds(), new TypeReference<List<Long>>() {}),
            entity.getDisplayName(),
            entity.getAvatarUrl(),
            entity.getCreatedAt() != null ? entity.getCreatedAt().toString() : null,
            0L,
            0L
        );
    }

    private static <T> List<T> parseList(String rawJson, TypeReference<List<T>> typeRef) {
        if (rawJson == null || rawJson.isBlank()) {
            return Collections.emptyList();
        }
        try {
            List<T> parsed = MAPPER.readValue(rawJson, typeRef);
            return parsed != null ? parsed : Collections.emptyList();
        } catch (Exception e) {
            return Collections.emptyList();
        }
    }
}
