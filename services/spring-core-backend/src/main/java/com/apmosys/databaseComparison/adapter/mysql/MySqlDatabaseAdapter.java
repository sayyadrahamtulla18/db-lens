package com.apmosys.databaseComparison.adapter.mysql;

import com.apmosys.databaseComparison.adapter.DatabaseAdapter;
import com.apmosys.databaseComparison.model.DatabaseConnection;
import com.apmosys.databaseComparison.model.enums.DatabaseType;
import org.springframework.stereotype.Component;

import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.DriverManager;
import java.sql.SQLException;

@Component
public class MySqlDatabaseAdapter implements DatabaseAdapter {

    @Override
    public DatabaseType getDatabaseType() {
        return DatabaseType.MYSQL;
    }

    @Override
    public String displayName() {
        return "MySQL";
    }

    @Override
    public Connection connect(DatabaseConnection connection) throws SQLException {
        if (connection.host() == null || connection.host().isBlank()) {
            throw new SQLException("MySQL Host / IP is required.");
        }
        String host = connection.effectiveHost();
        int port = connection.effectivePort();
        String database = connection.database() != null ? connection.database().trim() : "";
        String url = String.format(
                "jdbc:mysql://%s:%d/%s?useSSL=false&allowPublicKeyRetrieval=true&connectTimeout=5000&socketTimeout=15000",
                host, port, database);
        return DriverManager.getConnection(url, connection.username().trim(), connection.password());
    }

    @Override
    public String resolveMarketingVersion(DatabaseMetaData meta) throws SQLException {
        return meta.getDatabaseMajorVersion() + "." + meta.getDatabaseMinorVersion();
    }
}
