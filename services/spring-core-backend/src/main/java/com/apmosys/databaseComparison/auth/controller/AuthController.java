package com.apmosys.databaseComparison.auth.controller;

import com.apmosys.databaseComparison.auth.dto.AuthResponse;
import com.apmosys.databaseComparison.auth.dto.LoginRequest;
import com.apmosys.databaseComparison.auth.dto.RegisterRequest;
import com.apmosys.databaseComparison.auth.dto.UserResponse;
import com.apmosys.databaseComparison.auth.entity.UserEntity;
import com.apmosys.databaseComparison.auth.security.ClientIpResolver;
import com.apmosys.databaseComparison.auth.service.AuthService;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

import java.util.List;
import java.util.Map;

@RestController
@RequestMapping("/api/auth")
@RequiredArgsConstructor
public class AuthController {

    private final AuthService authService;
    private final ClientIpResolver clientIpResolver;

    @PostMapping("/register")
    @ResponseStatus(HttpStatus.OK)
    public AuthResponse register(@Valid @RequestBody RegisterRequest request) {
        return authService.register(request);
    }

    @PostMapping("/login")
    @ResponseStatus(HttpStatus.OK)
    public AuthResponse login(@Valid @RequestBody LoginRequest request, HttpServletRequest httpRequest) {
        return authService.login(request, clientIpResolver.resolve(httpRequest));
    }

    @PostMapping("/logout")
    @ResponseStatus(HttpStatus.OK)
    public Map<String, String> logout(
            @RequestHeader(value = HttpHeaders.AUTHORIZATION, required = false) String authorizationHeader) {
        authService.logout(authorizationHeader);
        return Map.of("status", "logged_out");
    }

    @GetMapping("/me")
    public UserResponse me(@AuthenticationPrincipal UserEntity currentUser) {
        if (currentUser == null) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Authentication token required");
        }
        return UserResponse.fromEntity(currentUser);
    }

    @GetMapping("/users/search")
    public List<UserResponse> searchUsers(
            @RequestParam(value = "q", defaultValue = "") String query,
            @AuthenticationPrincipal UserEntity currentUser) {
        if (currentUser == null) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Authentication token required");
        }
        return authService.searchUsers(query);
    }
}
