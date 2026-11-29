package com.apmosys.databaseComparison.auth.security;

import jakarta.servlet.http.HttpServletRequest;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

import java.net.InetAddress;
import java.net.UnknownHostException;
import java.util.ArrayList;
import java.util.List;

/**
 * Resolves the real client IP without trusting client-supplied forwarding headers
 * unless the direct peer is a configured trusted proxy.
 *
 * <p>When the peer is trusted, the right-most untrusted hop of {@code X-Forwarded-For}
 * is returned. This is the only hop that a trusted proxy appended, so rotating a
 * spoofed header cannot create a new rate-limit bucket.</p>
 */
@Component
@Slf4j
public class ClientIpResolver {

    private final List<TrustedRange> trustedRanges;

    public ClientIpResolver(
            @Value("${dblens.security.trusted-proxies:127.0.0.1,::1}") String trustedProxies) {
        this.trustedRanges = parseTrustedRanges(trustedProxies);
    }

    public String resolve(HttpServletRequest request) {
        String remoteAddr = normalize(request.getRemoteAddr());
        if (remoteAddr == null) {
            return "unknown";
        }
        if (!isTrusted(remoteAddr)) {
            return remoteAddr;
        }

        String forwardedFor = request.getHeader("X-Forwarded-For");
        if (forwardedFor != null && !forwardedFor.isBlank()) {
            String[] hops = forwardedFor.split(",");
            for (int i = hops.length - 1; i >= 0; i--) {
                String candidate = normalize(hops[i]);
                if (candidate == null || toAddress(candidate) == null) {
                    continue;
                }
                if (!isTrusted(candidate)) {
                    return candidate;
                }
            }
        }

        String realIp = normalize(request.getHeader("X-Real-IP"));
        if (realIp != null && toAddress(realIp) != null && !isTrusted(realIp)) {
            return realIp;
        }

        return remoteAddr;
    }

    private boolean isTrusted(String ip) {
        InetAddress address = toAddress(ip);
        if (address == null) {
            return false;
        }
        for (TrustedRange range : trustedRanges) {
            if (range.matches(address)) {
                return true;
            }
        }
        return false;
    }

    private static List<TrustedRange> parseTrustedRanges(String raw) {
        List<TrustedRange> ranges = new ArrayList<>();
        if (raw == null) {
            return ranges;
        }
        for (String part : raw.split(",")) {
            String value = part.trim();
            if (value.isEmpty()) {
                continue;
            }
            try {
                ranges.add(TrustedRange.parse(value));
            } catch (IllegalArgumentException ex) {
                log.warn("Ignoring invalid trusted proxy entry '{}': {}", value, ex.getMessage());
            }
        }
        return List.copyOf(ranges);
    }

    private static String normalize(String value) {
        if (value == null) {
            return null;
        }
        String trimmed = value.trim();
        if (trimmed.isEmpty()) {
            return null;
        }
        if (trimmed.startsWith("[") && trimmed.endsWith("]")) {
            trimmed = trimmed.substring(1, trimmed.length() - 1);
        }
        int zone = trimmed.indexOf('%');
        if (zone > 0) {
            trimmed = trimmed.substring(0, zone);
        }
        return trimmed;
    }

    /**
     * Parses only IP literals. Hostnames are rejected so an attacker cannot trigger
     * a DNS lookup by putting a hostname in a forwarding header.
     */
    private static InetAddress toAddress(String value) {
        String normalized = normalize(value);
        if (normalized == null) {
            return null;
        }
        try {
            if (normalized.indexOf(':') < 0) {
                byte[] ipv4 = parseIpv4(normalized);
                if (ipv4 == null) {
                    return null;
                }
                return InetAddress.getByAddress(ipv4);
            }
            if (!normalized.matches("[0-9a-fA-F:.]+")) {
                return null;
            }
            return InetAddress.getByName(normalized);
        } catch (UnknownHostException ex) {
            return null;
        }
    }

    private static byte[] parseIpv4(String value) {
        String[] parts = value.split("\\.", -1);
        if (parts.length != 4) {
            return null;
        }
        byte[] result = new byte[4];
        for (int i = 0; i < parts.length; i++) {
            String part = parts[i];
            if (part.isEmpty() || part.length() > 3) {
                return null;
            }
            int octet;
            try {
                octet = Integer.parseInt(part);
            } catch (NumberFormatException ex) {
                return null;
            }
            if (octet < 0 || octet > 255) {
                return null;
            }
            result[i] = (byte) octet;
        }
        return result;
    }

    private record TrustedRange(byte[] network, int prefixBits) {

        static TrustedRange parse(String value) {
            String[] parts = value.split("/", 2);
            InetAddress address = toAddress(parts[0]);
            if (address == null) {
                throw new IllegalArgumentException("not an IP address");
            }
            byte[] bytes = address.getAddress();
            int maxBits = bytes.length * 8;
            int prefix;
            try {
                prefix = parts.length == 2 ? Integer.parseInt(parts[1]) : maxBits;
            } catch (NumberFormatException ex) {
                throw new IllegalArgumentException("invalid prefix length");
            }
            if (prefix < 0 || prefix > maxBits) {
                throw new IllegalArgumentException("invalid prefix length");
            }
            return new TrustedRange(bytes, prefix);
        }

        boolean matches(InetAddress address) {
            byte[] candidate = address.getAddress();
            if (candidate.length != network.length) {
                return false;
            }
            int fullBytes = prefixBits / 8;
            int remainingBits = prefixBits % 8;
            for (int i = 0; i < fullBytes; i++) {
                if (candidate[i] != network[i]) {
                    return false;
                }
            }
            if (remainingBits == 0) {
                return true;
            }
            int mask = 0xFF << (8 - remainingBits);
            return (candidate[fullBytes] & mask) == (network[fullBytes] & mask);
        }
    }
}
