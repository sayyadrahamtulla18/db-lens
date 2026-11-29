package com.apmosys.databaseComparison.connection.service;

import com.apmosys.databaseComparison.adapter.DatabaseAdapter;
import com.apmosys.databaseComparison.adapter.DatabaseAdapterFactory;
import com.apmosys.databaseComparison.connection.dto.ConnectionTestResponse;
import com.apmosys.databaseComparison.model.DatabaseConnection;
import org.springframework.stereotype.Service;

import java.sql.Connection;
import java.sql.SQLException;

@Service
public class DatabaseConnectionService {

    private final DatabaseAdapterFactory adapterFactory;

    public DatabaseConnectionService(DatabaseAdapterFactory adapterFactory) {
        this.adapterFactory = adapterFactory;
    }

    public Connection connect(DatabaseConnection database) throws SQLException {
        DatabaseAdapter adapter = adapterFactory.getAdapter(database.resolvedType());
        return adapter.connect(database);
    }

    public ConnectionTestResponse testConnection(DatabaseConnection database) {
        DatabaseAdapter adapter = adapterFactory.getAdapter(database.resolvedType());
        return adapter.testConnection(database);
    }

    public DatabaseAdapter getAdapter(DatabaseConnection database) {
        return adapterFactory.getAdapter(database.resolvedType());
    }
}
