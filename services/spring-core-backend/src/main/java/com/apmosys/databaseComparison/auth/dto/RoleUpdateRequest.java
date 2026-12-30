package com.apmosys.databaseComparison.auth.dto;

import jakarta.validation.constraints.NotBlank;
import java.util.List;

public record RoleUpdateRequest(
    @NotBlank(message = "Role is required")
    String role,

    List<String> custom_permissions,

    List<Long> allowed_project_ids
) {}
