package com.apmosys.databaseComparison;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class DatabaseComparisonApplication {

	public static void main(String[] args) {
		String osUser = System.getProperty("user.name");
		if (osUser != null && (osUser.length() > 30 || osUser.contains("@"))) {
			int atIdx = osUser.indexOf('@');
			String safeUser = atIdx > 0 ? osUser.substring(0, atIdx) : osUser;
			if (safeUser.length() > 30) {
				safeUser = safeUser.substring(0, 30);
			}
			System.setProperty("oracle.jdbc.v$session.osuser", safeUser);
			System.setProperty("v$session.osuser", safeUser);
		}
		SpringApplication.run(DatabaseComparisonApplication.class, args);
	}

}
