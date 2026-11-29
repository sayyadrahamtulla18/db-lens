package com.apmosys.databaseComparison.auth;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@TestPropertySource(properties = {
        "dblens.security.login-max-attempts=5",
        "dblens.security.login-max-attempts-per-ip=3",
        "dblens.security.login-window-seconds=60"
})
class LoginRateLimiterIpLimitTest {

    @Autowired
    private MockMvc mockMvc;

    @Test
    void blocksAnIpAfterTooManyFailuresAcrossIdentifiers() throws Exception {
        for (int i = 0; i < 3; i++) {
            String body = "{\"username_or_email\": \"victim" + i + "\", \"password\": \"wrong\"}";
            mockMvc.perform(post("/api/auth/login")
                            .contentType(MediaType.APPLICATION_JSON)
                            .header("X-Forwarded-For", "198.51.100.44")
                            .content(body))
                    .andExpect(status().isUnauthorized());
        }

        String body = "{\"username_or_email\": \"victim3\", \"password\": \"wrong\"}";
        mockMvc.perform(post("/api/auth/login")
                        .contentType(MediaType.APPLICATION_JSON)
                        .header("X-Forwarded-For", "198.51.100.44")
                        .content(body))
                .andExpect(status().isTooManyRequests());
    }
}
