package com.apmosys.databaseComparison.auth.service;

import com.apmosys.databaseComparison.auth.dto.AdminCreateUserRequest;
import com.apmosys.databaseComparison.auth.dto.AdminStatsResponse;
import com.apmosys.databaseComparison.auth.dto.UserResponse;
import com.apmosys.databaseComparison.auth.entity.UserEntity;
import com.apmosys.databaseComparison.auth.entity.UserRole;
import com.apmosys.databaseComparison.auth.repository.UserRepository;
import com.apmosys.databaseComparison.auth.security.TokenBlacklistService;
import lombok.RequiredArgsConstructor;
import org.springframework.dao.DataAccessException;
import org.springframework.data.domain.Sort;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

import java.util.List;

/**
 * Handles administrative user management, RBAC role updates, and platform user metrics (SRP).
 */
@Service
@RequiredArgsConstructor
public class AdminUserService {

    private final UserRepository userRepository;
    private final PasswordEncoder passwordEncoder;
    private final TokenBlacklistService tokenBlacklistService;
    private final JdbcTemplate jdbcTemplate;

    @Transactional(readOnly = true)
    public AdminStatsResponse getAdminStats() {
        long totalUsers = userRepository.count();
        long adminCount = userRepository.countByRole(UserRole.ADMIN.value());
        long totalProjects = safeCount("SELECT COUNT(*) FROM projects");
        long totalScans = safeCount("SELECT COUNT(*) FROM comparison_reports");
        return new AdminStatsResponse(totalUsers, adminCount, totalProjects, totalScans, 8, "healthy");
    }

    private long safeCount(String countSql) {
        try {
            Long count = jdbcTemplate.queryForObject(countSql, Long.class);
            return count != null ? count : 0L;
        } catch (DataAccessException ex) {
            // Tables may not exist yet if Python Engine has not completed schema init on first boot.
            return 0L;
        }
    }

    @Transactional(readOnly = true)
    public List<UserResponse> listUsers() {
        return userRepository.findAll(Sort.by(Sort.Direction.ASC, "id")).stream()
                .map(UserResponse::fromEntity)
                .toList();
    }

    @Transactional
    public UserResponse createUser(AdminCreateUserRequest req) {
        UserRole role = UserRole.fromValue(req.role());
        String username = req.username().trim();
        String email = req.email().trim();

        if (userRepository.existsByUsernameOrEmail(username, email)) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "A user with this username or email already exists.");
        }

        UserEntity user = UserEntity.builder()
                .username(username)
                .email(email)
                .hashedPassword(passwordEncoder.encode(req.password()))
                .role(role.value())
                .build();

        return UserResponse.fromEntity(userRepository.save(user));
    }

    @Transactional
    public UserResponse updateUserRole(Long userId, String requestedRole) {
        UserRole newRole = UserRole.fromValue(requestedRole);
        UserEntity target = findUserOrThrow(userId);

        if (UserRole.ADMIN.value().equalsIgnoreCase(target.getRole())
                && newRole != UserRole.ADMIN
                && userRepository.countByRole(UserRole.ADMIN.value()) <= 1) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST,
                    "Cannot demote the last remaining administrator in the system.");
        }

        target.setRole(newRole.value());
        UserResponse updated = UserResponse.fromEntity(userRepository.save(target));
        tokenBlacklistService.revokeAllUserTokens(userId);
        return updated;
    }

    @Transactional
    public void deleteUser(Long userId, UserEntity currentUser) {
        if (currentUser != null && userId.equals(currentUser.getId())) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Cannot delete your own active account.");
        }

        UserEntity target = findUserOrThrow(userId);
        if (UserRole.ADMIN.value().equalsIgnoreCase(target.getRole())
                && userRepository.countByRole(UserRole.ADMIN.value()) <= 1) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "Cannot delete the last remaining administrator.");
        }

        userRepository.delete(target);
        tokenBlacklistService.revokeAllUserTokens(userId);
    }

    private UserEntity findUserOrThrow(Long userId) {
        return userRepository.findById(userId)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "User not found"));
    }
}
