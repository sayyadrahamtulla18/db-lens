package com.apmosys.databaseComparison.auth;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@TestPropertySource(properties = {
        "dblens.security.api-rate-limit-requests=3",
        "dblens.security.api-rate-limit-window-seconds=60"
})
class ApiRateLimitFilterTest {

    @Autowired
    private MockMvc mockMvc;

    @Test
    void enforcesPerIpRateLimitAndReturns429() throws Exception {
        for (int i = 2; i >= 0; i--) {
            mockMvc.perform(get("/api/auth/me").header("X-Forwarded-For", "203.0.113.55"))
                    .andExpect(status().isUnauthorized())
                    .andExpect(header().string("X-RateLimit-Limit", "3"))
                    .andExpect(header().string("X-RateLimit-Remaining", String.valueOf(i)));
        }

        // 4th request from same IP exceeds limit -> 429 Too Many Requests
        mockMvc.perform(get("/api/auth/me").header("X-Forwarded-For", "203.0.113.55"))
                .andExpect(status().isTooManyRequests())
                .andExpect(header().exists("Retry-After"))
                .andExpect(jsonPath("$.status").value(429));
    }

    @Test
    void ignoresSpoofedForwardedForFromUntrustedPeer() throws Exception {
        for (int i = 0; i < 3; i++) {
            mockMvc.perform(get("/api/auth/me")
                            .with(request -> {
                                request.setRemoteAddr("203.0.113.99");
                                return request;
                            })
                            .header("X-Forwarded-For", "198.51.100." + i))
                    .andExpect(status().isUnauthorized());
        }

        // Rotating X-Forwarded-For must not create a fresh bucket for an untrusted peer.
        mockMvc.perform(get("/api/auth/me")
                        .with(request -> {
                            request.setRemoteAddr("203.0.113.99");
                            return request;
                        })
                        .header("X-Forwarded-For", "198.51.100.200"))
                .andExpect(status().isTooManyRequests());
    }
}
