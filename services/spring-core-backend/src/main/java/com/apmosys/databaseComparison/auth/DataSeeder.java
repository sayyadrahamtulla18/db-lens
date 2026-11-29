package com.apmosys.databaseComparison.auth;

import com.apmosys.databaseComparison.auth.entity.UserEntity;
import com.apmosys.databaseComparison.auth.repository.UserRepository;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.CommandLineRunner;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Component;

/**
 * Seeds the default administrator account on startup if it does not already
 * exist.
 */
@Component
@RequiredArgsConstructor
@Slf4j
public class DataSeeder implements CommandLineRunner {

    private final UserRepository userRepository;
    private final PasswordEncoder passwordEncoder;

    @Value("${dblens.admin.username:admin}")
    private String adminUsername;

    @Value("${dblens.admin.email:admin@dblens.io}")
    private String adminEmail;

    @Value("${dblens.admin.password:Sayayd@18}")
    private String adminPassword;

    @Override
    public void run(String... args) {
        if (!userRepository.existsByUsernameOrEmail(adminUsername, adminEmail)) {
            UserEntity admin = UserEntity.builder()
                    .username(adminUsername)
                    .email(adminEmail)
                    .hashedPassword(passwordEncoder.encode(adminPassword))
                    .role("admin")
                    .build();
            userRepository.save(admin);
            log.info("Seeded default admin user: {}", adminUsername);
        }
    }
}
