package muldang;

import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.SQLException;
import org.flywaydb.core.Flyway;
import org.flywaydb.core.api.exception.FlywayValidateException;
import org.springframework.boot.flyway.autoconfigure.FlywayMigrationStrategy;
import org.springframework.stereotype.Component;

/** 테이블을 만들거나 옮기기 전에 데이터베이스의 버전을 본다. 맞지 않으면 자료를 건드리지 않고 멈춘다. */
@Component
class DatabaseVersion implements FlywayMigrationStrategy {
    static final int OLDEST_POSTGRESQL = 15;

    @Override
    public void migrate(Flyway flyway) {
        try (Connection connection = flyway.getConfiguration().getDataSource().getConnection()) {
            DatabaseMetaData database = connection.getMetaData();
            String problem = problemOf(database.getDatabaseProductName(), database.getDatabaseMajorVersion(), database.getDatabaseProductVersion());
            if (problem != null) {
                throw new CannotStart(problem);
            }
        } catch (SQLException e) {
            throw new CannotStart("데이터베이스에 연결할 수 없습니다. 데이터베이스가 실행 중인지 확인하고, 연결 주소와 계정, 비밀번호를 확인해 주세요. (" + e.getMessage() + ")");
        }
        try {
            flyway.migrate();
        } catch (FlywayValidateException e) {
            throw new CannotStart("이 데이터베이스는 더 새 버전의 제품에서 사용했거나 테이블을 직접 변경한 상태입니다. 더 새 버전으로 실행하거나 백업을 복원해 주세요. ("
                + e.getMessage() + ")");
        }
    }

    static String problemOf(String product, int major, String version) {
        return product.equals("PostgreSQL") && major < OLDEST_POSTGRESQL
            ? "PostgreSQL " + OLDEST_POSTGRESQL + " 이상이 필요합니다. 현재 버전은 " + version + "입니다. PostgreSQL 버전을 올린 뒤 다시 실행해 주세요." : null;
    }
}
