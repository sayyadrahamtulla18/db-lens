package com.apmosys.databaseComparison.auth.controller;

import com.apmosys.databaseComparison.auth.dto.AdminCreateUserRequest;
import com.apmosys.databaseComparison.auth.dto.AdminProjectSummary;
import com.apmosys.databaseComparison.auth.dto.AdminStatsResponse;
import com.apmosys.databaseComparison.auth.dto.AdminUpdateUserRequest;
import com.apmosys.databaseComparison.auth.dto.RoleUpdateRequest;
import com.apmosys.databaseComparison.auth.dto.UserResponse;
import com.apmosys.databaseComparison.auth.entity.UserEntity;
import com.apmosys.databaseComparison.auth.service.AdminUserService;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;
import java.util.Map;

@RestController
@RequestMapping("/api/admin")
@PreAuthorize("hasRole('ADMIN')")
@RequiredArgsConstructor
public class AdminController {

    private final AdminUserService adminUserService;

    @GetMapping("/stats")
    public AdminStatsResponse getStats() {
        return adminUserService.getAdminStats();
    }

    @GetMapping("/users")
    public List<UserResponse> listUsers() {
        return adminUserService.listUsers();
    }

    @GetMapping("/projects")
    public List<AdminProjectSummary> listProjects() {
        return adminUserService.listAllProjects();
    }

    @PostMapping("/users")
    @ResponseStatus(HttpStatus.CREATED)
    public UserResponse createUser(@Valid @RequestBody AdminCreateUserRequest request) {
        return adminUserService.createUser(request);
    }

    @PutMapping("/users/{userId}")
    public UserResponse updateUserIdentity(
            @PathVariable Long userId,
            @Valid @RequestBody AdminUpdateUserRequest request) {
        return adminUserService.updateUserIdentity(userId, request);
    }

    @PutMapping("/users/{userId}/role")
    public UserResponse updateUserRole(
            @PathVariable Long userId,
            @Valid @RequestBody RoleUpdateRequest request) {
        return adminUserService.updateUserRole(
                userId,
                request.role(),
                request.custom_permissions(),
                request.allowed_project_ids()
        );
    }

    @DeleteMapping("/users/{userId}")
    public Map<String, String> deleteUser(
            @PathVariable Long userId,
            @AuthenticationPrincipal UserEntity currentUser) {
        adminUserService.deleteUser(userId, currentUser);
        return Map.of("status", "deleted", "user_id", String.valueOf(userId));
    }
}
