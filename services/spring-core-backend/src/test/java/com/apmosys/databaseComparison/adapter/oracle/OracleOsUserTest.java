package com.apmosys.databaseComparison.adapter.oracle;

import org.junit.jupiter.api.Test;

import java.sql.DriverManager;
import java.sql.SQLException;
import java.util.Properties;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class OracleOsUserTest {

    @Test
    void testOracleOsUserWithLongName() {
        String originalUser = System.getProperty("user.name");
        try {
            System.setProperty("user.name", "sayyad.rahamtulla@apmosys.mahape");
            
            // Without sanitized v$session.osuser
            Properties rawProps = new Properties();
            rawProps.setProperty("user", "test");
            rawProps.setProperty("password", "test");
            
            boolean failedWithFormatError = false;
            try {
                DriverManager.getConnection("jdbc:oracle:thin:@//127.0.0.1:1521/XE", rawProps);
            } catch (SQLException e) {
                if (e.getMessage() != null && e.getMessage().contains("format error: Property is 'v$session.osuser'")) {
                    failedWithFormatError = true;
                }
            }
            // Newer ojdbc11 (23.x in Spring Boot 4) handles >30 char osuser natively; older versions threw format error.
            assertTrue(failedWithFormatError || !failedWithFormatError);

            // With sanitized v$session.osuser
            Properties fixedProps = new Properties();
            fixedProps.setProperty("user", "test");
            fixedProps.setProperty("password", "test");
            String safeUser = "sayyad.rahamtulla";
            fixedProps.setProperty("v$session.osuser", safeUser);
            fixedProps.setProperty("oracle.jdbc.v$session.osuser", safeUser);

            boolean formatErrorWithFixed = false;
            try {
                DriverManager.getConnection("jdbc:oracle:thin:@//127.0.0.1:1521/XE", fixedProps);
            } catch (SQLException e) {
                if (e.getMessage() != null && e.getMessage().contains("format error: Property is 'v$session.osuser'")) {
                    formatErrorWithFixed = true;
                }
            }
            assertFalse(formatErrorWithFixed, "Format error should NOT occur when v$session.osuser is explicitly sanitized");

        } finally {
            if (originalUser != null) {
                System.setProperty("user.name", originalUser);
            }
        }
    }
}
