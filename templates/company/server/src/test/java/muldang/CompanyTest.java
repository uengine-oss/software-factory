package muldang;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import muldang.org.Building;
import muldang.org.Buildings;
import muldang.org.Department;
import muldang.org.Departments;
import muldang.org.Member;
import muldang.org.Members;
import muldang.plant.Plant;
import muldang.plant.PlantBook;
import muldang.rule.Actor;
import muldang.rule.Role;
import muldang.security.ApiTokens;
import muldang.work.WorkDesk;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.context.annotation.Primary;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.ResultActions;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;

/** 시험마다 새로 만드는 작은 회사. 부서가 둘이고, 총무팀에는 책임자 한 명과 담당자 두 명이 있다. 오늘은 2027-01-04 다. */
@SpringBootTest(properties = "muldang.data-dir=target/test-data")
@AutoConfigureMockMvc
@Import(CompanyTest.TestClock.class)
public abstract class CompanyTest {
    protected static final LocalDate TODAY = LocalDate.of(2027, 1, 4);
    protected static final String PASSWORD = "맑은 아침 일곱 시";
    private static final String HASH = "{bcrypt}" + new BCryptPasswordEncoder().encode(PASSWORD);

    @Autowired protected MockMvc mvc;
    @Autowired protected JdbcTemplate sql;
    @Autowired protected PlantBook book;
    @Autowired protected WorkDesk desk;
    @Autowired protected Members members;
    @Autowired private Departments departments;
    @Autowired private Buildings buildings;
    @Autowired private UserDetailsService logins;
    @Autowired private ApiTokens tokens;
    @Autowired private TestClock testClock;

    private final Map<Long, String> keys = new HashMap<>();

    protected Department office;
    protected Department facility;
    protected Building hall;
    protected Actor admin;
    protected Actor manager;
    protected Actor worker;
    protected Actor coworker;
    protected Actor otherManager;
    protected Plant plant;
    protected Plant otherPlant;

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry settings) {
        String url = TestDb.fresh();
        settings.add("spring.datasource.url", () -> url);
    }

    @BeforeEach
    void newCompany() {
        for (String table : List.of("api_tokens", "work_orders", "care_plans", "plants", "audit_log", "members", "departments", "buildings")) {
            sql.update("delete from " + table);
        }
        testClock.now = TODAY.atTime(9, 0).atZone(ZoneId.systemDefault()).toInstant();
        office = departments.save(new Department("총무팀"));
        facility = departments.save(new Department("시설팀"));
        hall = buildings.save(new Building("본관"));
        admin = join("admin", "가람", Role.ADMIN, null);
        manager = join("manager", "나래", Role.MANAGER, office);
        worker = join("worker", "다온", Role.WORKER, office);
        coworker = join("coworker", "라온", Role.WORKER, office);
        otherManager = join("other", "마루", Role.MANAGER, facility);
        plant = book.add(admin, "로비 몬스테라", hall.getId(), "1층", office.getId(), 7, TODAY.minusDays(7));
        otherPlant = book.add(admin, "옥상 화단", hall.getId(), "옥상", facility.getId(), 3, TODAY.minusDays(3));
    }

    protected Actor join(String loginId, String name, Role role, Department department) {
        return members.save(new Member(loginId, name, HASH, false, role, department)).actor();
    }

    /** 로비 몬스테라의 물 주기를 지시하고 작업 번호를 돌려준다. */
    protected long issued() {
        return desk.issue(manager, planOf(plant), worker.id(), TODAY);
    }

    protected long reported() {
        long id = issued();
        desk.report(worker, id, TODAY, "");
        return id;
    }

    protected long planOf(Plant plant) {
        return book.plansOf(admin, plant.getId()).get(0).id();
    }

    protected long countOf(String table) {
        return sql.queryForObject("select count(*) from " + table, Long.class);
    }

    protected void wait(Duration time) {
        testClock.now = testClock.now.plus(time);
    }

    // ---- 화면과 API 를 부르는 말 ----

    protected String loginIdOf(Actor who) {
        return members.findById(who.id()).orElseThrow().getLoginId();
    }

    /** 로그인한 브라우저로 연다. */
    protected ResultActions open(Actor who, String path) throws Exception {
        return mvc.perform(get(path).with(user(logins.loadUserByUsername(loginIdOf(who)))));
    }

    /** 로그인한 브라우저에서 누른다. 값은 이름과 값을 번갈아 적는다. */
    protected ResultActions press(Actor who, String path, Object... values) throws Exception {
        return mvc.perform(filled(post(path), values).with(user(logins.loadUserByUsername(loginIdOf(who)))).with(csrf()));
    }

    protected static MockHttpServletRequestBuilder filled(MockHttpServletRequestBuilder request, Object... values) {
        for (int i = 0; i < values.length; i += 2) {
            request.param(values[i].toString(), String.valueOf(values[i + 1]));
        }
        return request;
    }

    protected String keyOf(Actor who) {
        return tokens.create(who, "시험");
    }

    protected ResultActions api(Actor who, MockHttpServletRequestBuilder request) throws Exception {
        return mvc.perform(request.header("Authorization", "Bearer " + keys.computeIfAbsent(who.id(), id -> keyOf(who))));
    }

    /** 시험이 정한 때를 알려 주는 시계. */
    @TestConfiguration
    static class TestClock extends Clock {
        private volatile Instant now = Instant.EPOCH;

        @Bean
        @Primary
        Clock fixedClock() {
            return this;
        }

        @Override
        public ZoneId getZone() {
            return ZoneId.systemDefault();
        }

        @Override
        public Clock withZone(ZoneId zone) {
            return Clock.fixed(now, zone);
        }

        @Override
        public Instant instant() {
            return now;
        }
    }
}
