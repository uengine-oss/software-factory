package muldang;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.UUID;
import javax.sql.DataSource;
import org.springframework.jdbc.datasource.DriverManagerDataSource;

/**
 * 시험에 쓸 빈 데이터베이스. 보통은 메모리 속의 H2 이고, TEST_DB_URL 을 주면 그 PostgreSQL 에서 같은 시험을 한다.
 * 예: TEST_DB_URL='jdbc:postgresql://127.0.0.1:5432/test?user=test&password=…' ./mvnw test
 * 시험마다 이름이 test_ 로 시작하는 자리(스키마)를 새로 만들어 쓴다.
 */
final class TestDb {
    private static final String POSTGRESQL = System.getenv("TEST_DB_URL");

    private TestDb() {
    }

    static String fresh() {
        String name = "test_" + UUID.randomUUID().toString().replace("-", "");
        if (POSTGRESQL == null || POSTGRESQL.isBlank()) {
            return "jdbc:h2:mem:" + name + ";MODE=PostgreSQL;DATABASE_TO_LOWER=TRUE;DB_CLOSE_DELAY=-1";
        }
        try (Connection connection = DriverManager.getConnection(POSTGRESQL); Statement sql = connection.createStatement()) {
            sql.execute("create schema " + name);
        } catch (SQLException e) {
            throw new IllegalStateException("TEST_DB_URL 의 PostgreSQL 에 이어지지 않습니다.", e);
        }
        return POSTGRESQL + (POSTGRESQL.contains("?") ? "&" : "?") + "currentSchema=" + name;
    }

    /** 서버를 거치지 않고 바로 잇는다. H2 는 스프링과 같은 이름(sa)으로 들어가야 한다. */
    static DataSource at(String url) {
        return url.startsWith("jdbc:h2:") ? new DriverManagerDataSource(url, "sa", "") : new DriverManagerDataSource(url);
    }
}
