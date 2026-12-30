package com.apmosys.databaseComparison.auth;

import tools.jackson.databind.JsonNode;
import tools.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.hamcrest.Matchers.greaterThanOrEqualTo;
import static org.hamcrest.Matchers.is;
import static org.hamcrest.Matchers.notNullValue;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class AuthAndRbacIntegrationTest {

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private ObjectMapper objectMapper;

    @Test
    void seededAdminCanLoginAndAccessMeAndAdminEndpoints() throws Exception {
        String adminToken = loginAndExtractToken("admin", "admin123");

        mockMvc.perform(get("/api/auth/me")
                        .header("Authorization", "Bearer " + adminToken))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.username", is("admin")))
                .andExpect(jsonPath("$.email", is("admin@dblens.io")))
                .andExpect(jsonPath("$.role", is("admin")));

        mockMvc.perform(get("/api/admin/stats")
                        .header("Authorization", "Bearer " + adminToken))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.total_users", greaterThanOrEqualTo(1)))
                .andExpect(jsonPath("$.admin_count", greaterThanOrEqualTo(1)))
                .andExpect(jsonPath("$.system_status", is("healthy")));
    }

    @Test
    void unauthenticatedRequestsAreRejectedWith401() throws Exception {
        mockMvc.perform(get("/api/auth/me"))
                .andExpect(status().isUnauthorized());

        mockMvc.perform(get("/api/admin/users"))
                .andExpect(status().isUnauthorized());
    }

    @Test
    void invalidCredentialsAreRejectedWith401() throws Exception {
        String body = """
                {"username_or_email": "admin", "password": "wrong-password"}
                """;
        mockMvc.perform(post("/api/auth/login")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(body))
                .andExpect(status().isUnauthorized());
    }

    @Test
    void registeredUserGetsJwtAndIsBlockedFromAdminEndpointsWith403() throws Exception {
        String registerPayload = """
                {"username": "devuser1", "email": "devuser1@dblens.io", "password": "secret123"}
                """;

        MvcResult registerResult = mockMvc.perform(post("/api/auth/register")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(registerPayload))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.access_token", notNullValue()))
                .andExpect(jsonPath("$.token_type", is("bearer")))
                .andExpect(jsonPath("$.user.role", is("user")))
                .andReturn();

        JsonNode root = objectMapper.readTree(registerResult.getResponse().getContentAsString());
        String userToken = root.get("access_token").asText();

        // User can access /api/auth/me
        mockMvc.perform(get("/api/auth/me")
                        .header("Authorization", "Bearer " + userToken))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.username", is("devuser1")));

        // User cannot access /api/admin/** -> 403 Forbidden
        mockMvc.perform(get("/api/admin/users")
                        .header("Authorization", "Bearer " + userToken))
                .andExpect(status().isForbidden());

        // Duplicate registration -> 400 Bad Request
        mockMvc.perform(post("/api/auth/register")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(registerPayload))
                .andExpect(status().isBadRequest());
    }

    @Test
    void adminCanProvisionUpdateRoleAndDeleteUserWhileLastAdminIsProtected() throws Exception {
        String adminToken = loginAndExtractToken("admin@dblens.io", "admin123");

        String createPayload = """
                {"username": "eng_alice", "email": "alice@dblens.io", "password": "password123", "role": "user"}
                """;

        MvcResult createResult = mockMvc.perform(post("/api/admin/users")
                        .header("Authorization", "Bearer " + adminToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(createPayload))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.username", is("eng_alice")))
                .andExpect(jsonPath("$.role", is("user")))
                .andReturn();

        long createdUserId = objectMapper.readTree(createResult.getResponse().getContentAsString()).get("id").asLong();

        // Update role to admin
        mockMvc.perform(put("/api/admin/users/" + createdUserId + "/role")
                        .header("Authorization", "Bearer " + adminToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"role\": \"admin\"}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.role", is("admin")));

        // Demote back to user so id=1 remains the last admin
        mockMvc.perform(put("/api/admin/users/" + createdUserId + "/role")
                        .header("Authorization", "Bearer " + adminToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"role\": \"user\"}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.role", is("user")));

        // Prevent demoting the last remaining admin (id=1)
        mockMvc.perform(put("/api/admin/users/1/role")
                        .header("Authorization", "Bearer " + adminToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"role\": \"user\"}"))
                .andExpect(status().isBadRequest());

        // Delete created user
        mockMvc.perform(delete("/api/admin/users/" + createdUserId)
                        .header("Authorization", "Bearer " + adminToken))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.status", is("deleted")));
    }

    @Test
    void logoutBlacklistsJwtImmediately() throws Exception {
        String registerPayload = """
                {"username": "logout_user", "email": "logout_user@dblens.io", "password": "secret123"}
                """;
        MvcResult reg = mockMvc.perform(post("/api/auth/register")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(registerPayload))
                .andExpect(status().isOk())
                .andReturn();
        String token = objectMapper.readTree(reg.getResponse().getContentAsString()).get("access_token").asText();

        mockMvc.perform(get("/api/auth/me").header("Authorization", "Bearer " + token))
                .andExpect(status().isOk());

        mockMvc.perform(post("/api/auth/logout").header("Authorization", "Bearer " + token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.status", is("logged_out")));

        mockMvc.perform(get("/api/auth/me").header("Authorization", "Bearer " + token))
                .andExpect(status().isUnauthorized());
    }

    @Test
    void roleUpdateImmediatelyRevokesExistingUserTokens() throws Exception {
        String adminToken = loginAndExtractToken("admin", "admin123");

        String createPayload = """
                {"username": "demote_target", "email": "demote@dblens.io", "password": "password123", "role": "user"}
                """;
        MvcResult created = mockMvc.perform(post("/api/admin/users")
                        .header("Authorization", "Bearer " + adminToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(createPayload))
                .andExpect(status().isCreated())
                .andReturn();
        long userId = objectMapper.readTree(created.getResponse().getContentAsString()).get("id").asLong();

        String userToken = loginAndExtractToken("demote_target", "password123");
        mockMvc.perform(get("/api/auth/me").header("Authorization", "Bearer " + userToken))
                .andExpect(status().isOk());

        // Admin changes role -> existing token must be revoked immediately
        mockMvc.perform(put("/api/admin/users/" + userId + "/role")
                        .header("Authorization", "Bearer " + adminToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"role\": \"admin\"}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.role", is("admin")));

        mockMvc.perform(get("/api/auth/me").header("Authorization", "Bearer " + userToken))
                .andExpect(status().isUnauthorized());

        // User can re-login and receive a fresh valid token with the updated role
        String freshToken = loginAndExtractToken("demote_target", "password123");
        mockMvc.perform(get("/api/auth/me").header("Authorization", "Bearer " + freshToken))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.role", is("admin")));
    }

    @Test
    void bruteForceLoginTriggers429RateLimit() throws Exception {
        String badLogin = """
                {"username_or_email": "bruteforce_victim", "password": "wrong"}
                """;
        for (int i = 0; i < 5; i++) {
            mockMvc.perform(post("/api/auth/login")
                            .contentType(MediaType.APPLICATION_JSON)
                            .content(badLogin))
                    .andExpect(status().isUnauthorized());
        }

        // 6th attempt within window must be blocked with 429 Too Many Requests
        mockMvc.perform(post("/api/auth/login")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(badLogin))
                .andExpect(status().isTooManyRequests());
    }

    private String loginAndExtractToken(String identifier, String password) throws Exception {
        String loginPayload = String.format(
                "{\"username_or_email\": \"%s\", \"password\": \"%s\"}", identifier, password);

        MvcResult result = mockMvc.perform(post("/api/auth/login")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(loginPayload))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.access_token", notNullValue()))
                .andReturn();

        return objectMapper.readTree(result.getResponse().getContentAsString()).get("access_token").asText();
    }
}
