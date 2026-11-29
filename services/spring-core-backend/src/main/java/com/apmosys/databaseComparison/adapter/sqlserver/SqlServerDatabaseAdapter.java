package com.apmosys.databaseComparison.adapter.sqlserver;

import com.apmosys.databaseComparison.adapter.DatabaseAdapter;
import com.apmosys.databaseComparison.model.DatabaseConnection;
import com.apmosys.databaseComparison.model.enums.DatabaseType;
import org.springframework.stereotype.Component;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;

@Component
public class SqlServerDatabaseAdapter implements DatabaseAdapter {

    @Override
    public DatabaseType getDatabaseType() {
        return DatabaseType.SQL_SERVER;
    }

    @Override
    public String displayName() {
        return "SQL Server";
    }

    @Override
    public Connection connect(DatabaseConnection connection) throws SQLException {
        if (connection.host() == null || connection.host().isBlank()) {
            throw new SQLException("SQL Server Host / IP is required.");
        }
        String host = connection.effectiveHost();
        int port = connection.effectivePort();
        String database = connection.database() != null ? connection.database().trim() : "";
        String url = String.format(
                "jdbc:sqlserver://%s:%d;databaseName=%s;encrypt=false;trustServerCertificate=true;loginTimeout=5;socketTimeout=15000",
                host, port, database);
        return DriverManager.getConnection(url, connection.username().trim(), connection.password());
    }
}
