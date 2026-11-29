package com.apmosys.databaseComparison.auth.dto;

import com.fasterxml.jackson.annotation.JsonProperty;

public record AdminStatsResponse(
    @JsonProperty("total_users")
    long totalUsers,

    @JsonProperty("admin_count")
    long adminCount,

    @JsonProperty("total_projects")
    long totalProjects,

    @JsonProperty("total_scans")
    long totalScans,

    @JsonProperty("active_connections")
    int activeConnections,

    @JsonProperty("system_status")
    String systemStatus
) {}
