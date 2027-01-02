package muldang;

import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.SQLException;
import org.flywaydb.core.Flyway;
import org.flywaydb.core.api.exception.FlywayValidateException;
import org.springframework.boot.flyway.autoconfigure.FlywayMigrationStrategy;
import org.springframework.stereotype.Component;

/** 표를 만들거나 옮기기 전에 데이터베이스의 판을 본다. 맞지 않으면 자료를 건드리지 않고 멈춘다. */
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
            throw new CannotStart("데이터베이스에 이어지지 않습니다. 켜져 있는지, 주소와 계정과 암호가 맞는지 확인해 주세요. (" + e.getMessage() + ")");
        }
        try {
            flyway.migrate();
        } catch (FlywayValidateException e) {
            throw new CannotStart("이 데이터베이스는 더 새 판이 쓰던 것이거나, 표를 손으로 바꾼 것입니다. 더 새 판으로 켜거나 백업에서 되살려 주세요. ("
                + e.getMessage() + ")");
        }
    }

    static String problemOf(String product, int major, String version) {
        return product.equals("PostgreSQL") && major < OLDEST_POSTGRESQL
            ? "PostgreSQL " + OLDEST_POSTGRESQL + " 이상이 필요합니다. 지금은 " + version + " 입니다." : null;
    }
}
