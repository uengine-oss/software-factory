package muldang;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.LocalDate;
import muldang.plant.PlantBook;
import muldang.rule.Actor;
import muldang.rule.CareKind;
import muldang.rule.Role;
import muldang.rule.WorkStatus;
import muldang.work.WorkDesk;
import org.flywaydb.core.Flyway;
import org.junit.jupiter.api.Test;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.jdbc.core.JdbcTemplate;

/** 옛 버전이 쓰던 데이터베이스에 새 버전을 켠다. */
class UpgradeTest {
    private final String url = TestDb.fresh();
    private final JdbcTemplate sql = new JdbcTemplate(TestDb.at(url));

    @Test
    void 옛_버전의_화분과_작업이_새_버전에서_그대로_이어진다() {
        Flyway.configure().dataSource(sql.getDataSource()).target("1").load().migrate();
        sql.execute("insert into departments (name) values ('총무팀')");
        sql.execute("insert into buildings (name) values ('본관')");
        for (String who : new String[] {"'boss', '나래', 'x', 'MANAGER'", "'hand', '다온', 'x', 'WORKER'"}) {
            sql.execute("insert into members (login_id, name, password_hash, role, department_id, active, must_change_password, failed_logins, session_stamp)"
                + " values (" + who + ", 1, true, false, 0, 0)");
        }
        sql.execute("insert into plants (name, building_id, floor, department_id, every_days, last_watered, retired) values"
            + " ('몬스테라', 1, '1층', 1, 7, '2026-12-28', false), ('난초', 1, '2층', 1, 14, null, false)");
        sql.execute("insert into work_orders (plant_id, department_id, worker_id, issued_by, issued_on, due_on, status, done_on, note,"
            + " reported_by, decided_by, reason, open_plant_id, version) values"
            + " (1, 1, 2, 1, '2026-12-28', '2026-12-28', 'APPROVED', '2026-12-28', '', 2, 1, '', null, 2),"
            + " (1, 1, 2, 1, '2027-01-04', '2027-01-04', 'REPORTED', '2027-01-04', '흙이 젖음', 2, null, '', 1, 1)");

        try (ConfigurableApplicationContext server = start()) {
            Actor boss = new Actor(1, "나래", Role.MANAGER, 1L);
            WorkDesk desk = server.getBean(WorkDesk.class);
            PlantBook book = server.getBean(PlantBook.class);
            assertEquals(WorkStatus.APPROVED, desk.get(boss, 1).status());
            assertEquals("흙이 젖음", desk.get(boss, 2).note());
            var water = book.plansOf(boss, 1).get(0);
            assertEquals(CareKind.WATER, water.kind());
            assertEquals(7, water.everyDays());
            assertEquals(2, water.openWorkId(), "옛 버전에서 하던 작업이 이어져 있다");
            // 옛 버전에서 보고한 작업을 새 버전에서 승인한다
            desk.approve(boss, 2);
            assertEquals(LocalDate.of(2027, 1, 4), book.plansOf(boss, 1).get(0).lastDone());
        }
    }

    @Test
    void 더_새_버전이_쓰던_데이터베이스는_열지_않는다() {
        start().close();
        sql.update("insert into flyway_schema_history (installed_rank, version, description, type, script, checksum, installed_by, execution_time, success)"
            + " values (99, '99', 'future', 'SQL', 'V99__future.sql', 1, 'x', 1, true)");
        String reason = reasonOf(assertThrows(Exception.class, this::start));
        assertTrue(reason.contains("더 새 버전의 제품에서 사용했거나") && reason.contains("99"), reason);
    }

    @Test
    void 낮은_PostgreSQL_은_받지_않는다() {
        assertTrue(DatabaseVersion.problemOf("PostgreSQL", 14, "14.9").contains("PostgreSQL 15 이상"));
        assertEquals(null, DatabaseVersion.problemOf("PostgreSQL", 15, "15.0"));
    }

    private ConfigurableApplicationContext start() {
        return new SpringApplicationBuilder(App.class).run(
            "--server.port=0", "--spring.datasource.url=" + url, "--muldang.data-dir=target/upgrade-data");
    }

    private static String reasonOf(Throwable e) {
        return e.getCause() == null ? e.getMessage() : reasonOf(e.getCause());
    }
}
