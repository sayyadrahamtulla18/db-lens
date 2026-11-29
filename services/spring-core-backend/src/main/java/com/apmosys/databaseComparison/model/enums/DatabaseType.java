package com.apmosys.databaseComparison.model.enums;

public enum DatabaseType {
    MYSQL("MySQL", 3306, "com.mysql.cj.jdbc.Driver"),
    SQL_SERVER("SQL Server", 1433, "com.microsoft.sqlserver.jdbc.SQLServerDriver"),
    ORACLE("Oracle", 1521, "oracle.jdbc.OracleDriver"),
    POSTGRESQL("PostgreSQL", 5432, "org.postgresql.Driver");

    private final String displayName;
    private final int defaultPort;
    private final String driverClassName;

    DatabaseType(String displayName, int defaultPort, String driverClassName) {
        this.displayName = displayName;
        this.defaultPort = defaultPort;
        this.driverClassName = driverClassName;
    }

    public String getDisplayName() {
        return displayName;
    }

    public int getDefaultPort() {
        return defaultPort;
    }

    public String getDriverClassName() {
        return driverClassName;
    }

    public static DatabaseType fromString(String value) {
        if (value == null || value.trim().isEmpty()) {
            return MYSQL;
        }
        String clean = value.trim().toUpperCase().replace("-", "_").replace(" ", "_");
        for (DatabaseType type : values()) {
            if (type.name().equalsIgnoreCase(clean)) {
                return type;
            }
        }
        if (clean.contains("SQLSERVER") || clean.contains("MSSQL")) {
            return SQL_SERVER;
        }
        if (clean.contains("ORACLE")) {
            return ORACLE;
        }
        if (clean.contains("POSTGRES") || clean.equals("PG")) {
            return POSTGRESQL;
        }
        return MYSQL;
    }
}
