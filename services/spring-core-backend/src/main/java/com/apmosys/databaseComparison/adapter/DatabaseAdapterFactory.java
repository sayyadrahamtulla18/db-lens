package com.apmosys.databaseComparison.adapter;

import com.apmosys.databaseComparison.model.enums.DatabaseType;
import org.springframework.stereotype.Component;

import java.util.EnumMap;
import java.util.List;
import java.util.Map;

@Component
public class DatabaseAdapterFactory {

    private final Map<DatabaseType, DatabaseAdapter> adapters = new EnumMap<>(DatabaseType.class);

    public DatabaseAdapterFactory(List<DatabaseAdapter> adapterList) {
        for (DatabaseAdapter adapter : adapterList) {
            adapters.put(adapter.getDatabaseType(), adapter);
        }
    }

    public DatabaseAdapter getAdapter(DatabaseType type) {
        DatabaseType resolved = type != null ? type : DatabaseType.MYSQL;
        DatabaseAdapter adapter = adapters.get(resolved);
        if (adapter == null) {
            adapter = adapters.get(DatabaseType.MYSQL);
        }
        return adapter;
    }
}
