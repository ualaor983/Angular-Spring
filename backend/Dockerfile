FROM maven:3.9.11-eclipse-temurin-17 AS build
WORKDIR /workspace/backend

COPY backend/pom.xml pom.xml
RUN mvn -q -DskipTests dependency:go-offline

COPY backend/src src
RUN mvn -q -DskipTests package

FROM eclipse-temurin:17-jre
WORKDIR /app

COPY --from=build /workspace/backend/target/backend-0.0.1-SNAPSHOT.jar /app/app.jar
COPY scripts/items.json /app/data/items.json

EXPOSE 8080

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
