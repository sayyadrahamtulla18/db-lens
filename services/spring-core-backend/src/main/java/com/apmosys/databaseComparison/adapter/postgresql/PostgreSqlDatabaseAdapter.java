package com.apmosys.databaseComparison.adapter.postgresql;

import com.apmosys.databaseComparison.adapter.DatabaseAdapter;
import com.apmosys.databaseComparison.model.DatabaseConnection;
import com.apmosys.databaseComparison.model.enums.DatabaseType;
import org.springframework.stereotype.Component;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;
import java.util.Properties;

@Component
public class PostgreSqlDatabaseAdapter implements DatabaseAdapter {

    @Override
    public DatabaseType getDatabaseType() {
        return DatabaseType.POSTGRESQL;
    }

    @Override
    public String displayName() {
        return "PostgreSQL";
    }

    @Override
    public Connection connect(DatabaseConnection connection) throws SQLException {
        if (connection.host() == null || connection.host().isBlank()) {
            throw new SQLException("PostgreSQL Host / IP is required.");
        }
        String host = connection.effectiveHost();
        int port = connection.effectivePort();
        String database = connection.database() != null && !connection.database().isBlank()
                ? connection.database().trim()
                : "postgres";

        String url = String.format("jdbc:postgresql://%s:%d/%s?connectTimeout=5&socketTimeout=15", host, port, database);

        Properties props = new Properties();
        if (connection.username() != null) {
            props.setProperty("user", connection.username().trim());
        }
        if (connection.password() != null) {
            props.setProperty("password", connection.password());
        }
        return DriverManager.getConnection(url, props);
    }
}
