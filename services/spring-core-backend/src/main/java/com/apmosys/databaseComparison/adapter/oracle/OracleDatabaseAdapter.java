package com.apmosys.databaseComparison.adapter.oracle;

import com.apmosys.databaseComparison.adapter.DatabaseAdapter;
import com.apmosys.databaseComparison.model.DatabaseConnection;
import com.apmosys.databaseComparison.model.enums.DatabaseType;
import org.springframework.stereotype.Component;

import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.DriverManager;
import java.sql.SQLException;
import java.util.Properties;

@Component
public class OracleDatabaseAdapter implements DatabaseAdapter {

    @Override
    public DatabaseType getDatabaseType() {
        return DatabaseType.ORACLE;
    }

    @Override
    public String displayName() {
        return "Oracle";
    }

    @Override
    public Connection connect(DatabaseConnection connection) throws SQLException {
        if (connection.host() == null || connection.host().isBlank()) {
            throw new SQLException("Oracle Host / IP is required.");
        }
        String host = connection.effectiveHost();
        int port = connection.effectivePort();

        String service = connection.database() != null && !connection.database().isBlank()
                ? connection.database().trim()
                : (connection.sidOrServiceName() != null ? connection.sidOrServiceName().trim() : "");

        if (service.isBlank()) {
            throw new SQLException("Oracle Database / Service Name is required.");
        }

        String url = String.format("jdbc:oracle:thin:@//%s:%d/%s", host, port, service);

        Properties props = new Properties();
        if (connection.username() != null) {
            props.setProperty("user", connection.username().trim());
        }
        if (connection.password() != null) {
            props.setProperty("password", connection.password());
        }

        String safeOsUser = sanitizeOsUser(System.getProperty("user.name"));
        props.setProperty("v$session.osuser", safeOsUser);
        props.setProperty("oracle.jdbc.v$session.osuser", safeOsUser);
        props.setProperty("v$session.program", "DB-Lens");
        props.setProperty("oracle.jdbc.v$session.program", "DB-Lens");

        return DriverManager.getConnection(url, props);
    }

    @Override
    public String resolveMarketingVersion(DatabaseMetaData meta) throws SQLException {
        int major = meta.getDatabaseMajorVersion();
        if (major == 11) {
            return "11g";
        }
        if (major >= 23) {
            return "23ai";
        }
        return major + "c";
    }

    private String sanitizeOsUser(String raw) {
        if (raw == null || raw.isBlank()) {
            return "oracle_client";
        }
        String sanitized = raw.trim();
        int atIdx = sanitized.indexOf('@');
        if (atIdx > 0) {
            sanitized = sanitized.substring(0, atIdx);
        }
        if (sanitized.length() > 30) {
            sanitized = sanitized.substring(0, 30);
        }
        return sanitized.isEmpty() ? "oracle_client" : sanitized;
    }
}
