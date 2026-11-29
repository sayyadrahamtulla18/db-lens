package com.apmosys.databaseComparison.connection.dto;

/**
 * Typed response payload for database preflight connectivity tests.
 */
public record ConnectionTestResponse(
    boolean connected,
    long latencyMs,
    String message,
    String databaseType,
    String databaseVersion,
    String detectedVersion
) {}
