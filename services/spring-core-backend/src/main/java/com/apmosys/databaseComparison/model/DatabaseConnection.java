package com.apmosys.databaseComparison.model;

import com.apmosys.databaseComparison.model.enums.DatabaseType;
import com.fasterxml.jackson.annotation.JsonAlias;
import com.fasterxml.jackson.annotation.JsonProperty;
import jakarta.validation.constraints.NotBlank;

public record DatabaseConnection(
    @JsonAlias({"databaseType", "dbType"})
    DatabaseType type,

    @NotBlank
    String host,

    Integer port,

    @NotBlank
    String username,

    @NotBlank
    String password,

    @JsonAlias({"databaseName", "dbName"})
    @NotBlank
    String database,

    @JsonAlias({"schemaName"})
    String schema,

    String sidOrServiceName,

    String environment,

    @JsonProperty("databaseVersion")
    @JsonAlias({"version", "dbVersion"})
    String databaseVersion
) {
    public DatabaseConnection(String host, Integer port, String username, String password, String database) {
        this(DatabaseType.MYSQL, host, port, username, password, database, null, null, null, null);
    }

    public DatabaseConnection(DatabaseType type, String host, Integer port, String username, String password, String database, String schema, String sidOrServiceName, String environment) {
        this(type, host, port, username, password, database, schema, sidOrServiceName, environment, null);
    }

    public DatabaseType resolvedType() {
        return type != null ? type : DatabaseType.MYSQL;
    }

    public int effectivePort() {
        if (port != null && port > 0) {
            return port;
        }
        return resolvedType().getDefaultPort();
    }

    public String effectiveHost() {
        if (host == null || host.isBlank()) {
            return "localhost";
        }
        String trimmed = host.trim();
        if ("localhost".equalsIgnoreCase(trimmed) || "127.0.0.1".equals(trimmed)) {
            try {
                java.net.InetAddress.getByName("host.docker.internal");
                return "host.docker.internal";
            } catch (Exception ignored) {
            }
        }
        return trimmed;
    }

    public String effectiveSchema() {
        if (schema != null && !schema.isBlank()) {
            return schema.trim();
        }
        if (resolvedType() == DatabaseType.SQL_SERVER) {
            return "dbo";
        }
        if (resolvedType() == DatabaseType.ORACLE) {
            return username != null ? username.trim().toUpperCase() : null;
        }
        if (resolvedType() == DatabaseType.POSTGRESQL) {
            return "public";
        }
        return database != null ? database.trim() : null;
    }

    public DatabaseConnection withDatabaseVersion(String newVersion) {
        return new DatabaseConnection(
            type, host, port, username, password, database, schema, sidOrServiceName, environment, newVersion
        );
    }
}
