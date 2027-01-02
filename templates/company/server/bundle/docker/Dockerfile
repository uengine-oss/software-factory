# 설치 묶음의 맨 위 폴더에서 만든다: docker compose -f docker/compose.yaml up -d --build
ARG JAVA_IMAGE=eclipse-temurin:21-jre
FROM ${JAVA_IMAGE}
RUN useradd --system --uid 10001 muldang && install -d -o muldang /data
COPY lib/muldang-server.jar /app/muldang-server.jar
USER muldang
EXPOSE 4320
ENTRYPOINT ["java", "-jar", "/app/muldang-server.jar", "--server.address=0.0.0.0", "--muldang.data-dir=/data"]
