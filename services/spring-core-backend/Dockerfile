# ==============================================================================
# Tier 3: Core Backend Layer - Spring Boot 4 (Java 21) Service Dockerfile
# ==============================================================================

# Stage 1: Build Application
FROM eclipse-temurin:21-jdk-alpine AS build
WORKDIR /app

COPY .mvn/ .mvn/
COPY mvnw pom.xml ./
RUN chmod +x mvnw && ./mvnw dependency:go-offline -B

COPY src/ src/
RUN ./mvnw clean package -DskipTests

# Stage 2: Minimal Runtime JRE
FROM eclipse-temurin:21-jre-alpine
WORKDIR /app

RUN addgroup -S dblens && adduser -S dblens -G dblens
USER dblens:dblens

COPY --from=build /app/target/*.jar app.jar

ENV SERVER_PORT=8080 \
    JAVA_OPTS="-Xms256m -Xmx512m -XX:+UseG1GC"

EXPOSE 8080
ENTRYPOINT ["sh", "-c", "java $JAVA_OPTS -jar app.jar"]

