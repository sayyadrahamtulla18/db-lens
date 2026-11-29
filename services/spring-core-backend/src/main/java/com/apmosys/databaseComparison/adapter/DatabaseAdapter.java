package com.apmosys.databaseComparison.adapter;

import com.apmosys.databaseComparison.connection.dto.ConnectionTestResponse;
import com.apmosys.databaseComparison.model.DatabaseConnection;
import com.apmosys.databaseComparison.model.enums.DatabaseType;

import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.SQLException;

public interface DatabaseAdapter {

    DatabaseType getDatabaseType();

    String displayName();

    Connection connect(DatabaseConnection connection) throws SQLException;

    default String resolveMarketingVersion(DatabaseMetaData meta) throws SQLException {
        return String.valueOf(meta.getDatabaseMajorVersion());
    }

    /**
     * Shared template method for testing JDBC connectivity, measuring latency, and extracting server metadata.
     */
    default ConnectionTestResponse testConnection(DatabaseConnection connection) {
        long start = System.currentTimeMillis();
        String dbTypeName = getDatabaseType().name();
        try (Connection conn = connect(connection)) {
            boolean valid = conn.isValid(5);
            long latency = System.currentTimeMillis() - start;
            String message = valid
                    ? displayName() + " connection successful"
                    : displayName() + " connection validation failed";

            String databaseVersion = null;
            String detectedVersion = null;
            try {
                DatabaseMetaData meta = conn.getMetaData();
                databaseVersion = resolveMarketingVersion(meta);
                detectedVersion = meta.getDatabaseProductVersion();
            } catch (Exception ignored) {
            }

            return new ConnectionTestResponse(valid, latency, message, dbTypeName, databaseVersion, detectedVersion);
        } catch (Exception e) {
            String errorMsg = e.getMessage() != null
                    ? e.getMessage()
                    : "Failed to connect to " + displayName() + " database";
            return new ConnectionTestResponse(false, -1L, errorMsg, dbTypeName, null, null);
        }
    }
}
