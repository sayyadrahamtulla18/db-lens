package com.apmosys.databaseComparison.connection.controller;

import com.apmosys.databaseComparison.connection.dto.ConnectionTestResponse;
import com.apmosys.databaseComparison.connection.service.DatabaseConnectionService;
import com.apmosys.databaseComparison.model.DatabaseConnection;
import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/database")
public class ConnectionController {

    private final DatabaseConnectionService connectionService;

    public ConnectionController(DatabaseConnectionService connectionService) {
        this.connectionService = connectionService;
    }

    @PostMapping("/test")
    public ResponseEntity<ConnectionTestResponse> testConnection(@Valid @RequestBody DatabaseConnection database) {
        return ResponseEntity.ok(connectionService.testConnection(database));
    }
}
