package muldang;

import static org.hamcrest.Matchers.containsString;
import static org.hamcrest.Matchers.not;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestBuilders.formLogin;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.response.SecurityMockMvcResultMatchers.authenticated;
import static org.springframework.security.test.web.servlet.response.SecurityMockMvcResultMatchers.unauthenticated;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.flash;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.redirectedUrl;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.time.Duration;
import muldang.org.Organization;
import muldang.rule.Role;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.mock.web.MockHttpSession;

/** 나쁜 마음을 먹은 사람처럼 불러 본다. */
class AttackTest extends CompanyTest {
    @Autowired
    private Organization organization;

    // ---- 다른 사이트가 누르게 하기(CSRF) ----

    @Test
    void 다른_사이트에서_보낸_누르기는_받지_않는다() throws Exception {
        MockHttpSession browser = login("manager");
        long id = reported();
        for (String path : new String[] {"/work/" + id + "/approve", "/plants", "/me/password", "/me/tokens", "/logout"}) {
            mvc.perform(post(path).session(browser)).andExpect(status().isForbidden());
        }
        assertEquals("REPORTED", sql.queryForObject("select status from work_orders", String.class));
    }

    @Test
    void API_는_로그인한_브라우저로_부를_수_없다() throws Exception {
        MockHttpSession browser = login("manager");
        mvc.perform(get("/api/v1/plants").session(browser)).andExpect(status().isUnauthorized());
        mvc.perform(post("/api/v1/work-orders/" + reported() + "/approve").session(browser).with(csrf())).andExpect(status().isUnauthorized());
    }

    // ---- 로그인 ----

    @Test
    void 다섯_번_틀리면_맞는_비밀번호로도_15분_동안_들어오지_못한다() throws Exception {
        for (int i = 0; i < 5; i++) {
            mvc.perform(formLogin().user("worker").password("틀린 비밀번호")).andExpect(redirectedUrl("/login?wrong"));
        }
        mvc.perform(formLogin().user("worker").password(PASSWORD)).andExpect(redirectedUrl("/login?wrong")).andExpect(unauthenticated());
        assertEquals(1, sql.queryForObject("select count(*) from audit_log where action = '로그인 잠김'", Long.class));
        wait(Duration.ofMinutes(16));
        mvc.perform(formLogin().user("worker").password(PASSWORD)).andExpect(authenticated());
    }

    @Test
    void 없는_아이디와_틀린_비밀번호와_쓰지_못하게_한_사람의_답이_같다() throws Exception {
        sql.update("update members set active = false where login_id = 'coworker'");
        for (String loginId : new String[] {"nobody", "worker"}) {
            mvc.perform(formLogin().user(loginId).password("틀린 비밀번호")).andExpect(redirectedUrl("/login?wrong"));
        }
        mvc.perform(formLogin().user("coworker").password(PASSWORD)).andExpect(redirectedUrl("/login?wrong")).andExpect(unauthenticated());
    }

    @Test
    void 권한을_바꾸거나_비밀번호를_다시_정하면_열려_있던_화면이_끊긴다() throws Exception {
        MockHttpSession browser = login("manager");
        mvc.perform(get("/approvals").session(browser)).andExpect(status().isOk());
        organization.placeMember(admin, manager.id(), Role.WORKER, office.getId(), true);
        mvc.perform(get("/approvals").session(browser)).andExpect(redirectedUrl("/login?ended"));

        MockHttpSession another = login("worker");
        organization.resetPassword(admin, worker.id(), "새로 받은 비밀번호 7");
        mvc.perform(get("/").session(another)).andExpect(redirectedUrl("/login?ended"));
    }

    @Test
    void 처음_받은_비밀번호를_바꾸기_전에는_다른_화면을_열지_못한다() throws Exception {
        press(admin, "/people", "loginId", "newbie", "name", "하늘", "role", "WORKER", "department", office.getId(), "password", PASSWORD)
            .andExpect(flash().attributeExists("done"));
        MockHttpSession browser = login("newbie");
        for (String path : new String[] {"/", "/work", "/api/docs", "/me"}) {
            mvc.perform(get(path).session(browser)).andExpect(redirectedUrl("/me/password"));
        }
        mvc.perform(filled(post("/me/password"), "now", PASSWORD, "password", "내가 정한 비밀번호 9", "again", "내가 정한 비밀번호 9").session(browser).with(csrf()))
            .andExpect(redirectedUrl("/login?changed"));
        mvc.perform(formLogin().user("newbie").password("내가 정한 비밀번호 9")).andExpect(authenticated());
    }

    // ---- API 키 ----

    @Test
    void 끝난_API_키와_그만둔_사람의_키와_지어낸_키는_듣지_않는다() throws Exception {
        String key = keyOf(worker);
        assertEquals(200, callWith(key));
        assertFalse(sql.queryForObject("select hash from api_tokens", String.class).contains(key), "API 키 그대로는 남지 않는다");
        assertEquals(401, callWith(key + "x"));
        assertEquals(401, callWith(""));
        organization.resetPassword(admin, worker.id(), "새로 받은 비밀번호 7");
        assertEquals(401, callWith(key));

        String another = keyOf(coworker);
        wait(Duration.ofDays(91));
        assertEquals(401, callWith(another));

        String third = keyOf(manager);
        organization.placeMember(admin, manager.id(), Role.MANAGER, office.getId(), false);
        assertEquals(401, callWith(third));
    }

    @Test
    void 남의_API_키는_지우지_못한다() throws Exception {
        keyOf(worker);
        long id = sql.queryForObject("select id from api_tokens", Long.class);
        press(manager, "/me/tokens/" + id + "/delete").andExpect(status().isNotFound());
        press(worker, "/me/tokens/" + id + "/delete").andExpect(redirectedUrl("/me"));
        assertEquals(0, countOf("api_tokens"));
    }

    // ---- 이상한 값 ----

    @Test
    void 이름에_적은_HTML_은_글자로만_보인다() throws Exception {
        press(manager, "/plants", "name", "<script>alert(1)</script>", "building", hall.getId(), "floor", "<b>1층</b>", "department", office.getId());
        open(manager, "/plants").andExpect(content().string(containsString("&lt;script&gt;alert(1)&lt;/script&gt;")))
            .andExpect(content().string(not(containsString("<script>")))).andExpect(content().string(not(containsString("<b>1층"))));
    }

    @Test
    void 바깥의_스크립트를_부르지_않고_다른_사이트_안에_들어가지_않는다() throws Exception {
        mvc.perform(get("/login")).andExpect(header().string("Content-Security-Policy", containsString("default-src 'self'")))
            .andExpect(header().string("Content-Security-Policy", containsString("frame-ancestors 'none'")))
            .andExpect(header().string("X-Content-Type-Options", "nosniff"));
    }

    @Test
    void 틀린_값은_이유를_알리고_아무것도_남기지_않는다() throws Exception {
        long plants = countOf("plants");
        Object[][] wrong = {
            {"name", " ", "building", hall.getId(), "floor", "1층", "department", office.getId()},
            {"name", "=합계", "building", hall.getId(), "floor", "1층", "department", office.getId()},
            {"name", "가".repeat(41), "building", hall.getId(), "floor", "1층", "department", office.getId()},
            {"name", "허브", "building", hall.getId(), "floor", "1".repeat(21), "department", office.getId()},
            {"name", "허브", "building", "' or 1=1 --", "floor", "1층", "department", office.getId()},
            {"name", "허브", "building", hall.getId(), "floor", "1층", "department", office.getId(), "everyDays", 366},
            {"name", "허브", "building", hall.getId(), "floor", "1층", "department", office.getId(), "everyDays", 7, "lastWatered", TODAY.plusDays(1)},
        };
        for (Object[] values : wrong) {
            press(manager, "/plants", values).andExpect(redirectedUrl("/plants")).andExpect(flash().attributeExists("problem"));
        }
        assertEquals(plants, countOf("plants"));
        open(manager, "/plants?q=' or 1=1 --").andExpect(content().string(not(containsString("로비 몬스테라"))));
        for (String path : new String[] {"/work?page=abc", "/work?page=-1", "/work?state=%3Cscript%3E", "/work?department=x", "/report?from=2027-02-30"}) {
            int status = open(manager, path).andReturn().getResponse().getStatus();
            assertEquals(true, status == 200 || status == 302, path + " " + status);
        }
    }

    @Test
    void API_의_틀린_값은_400_번대로_답하고_안쪽_사정을_보이지_않는다() throws Exception {
        for (String body : new String[] {"", "{", "{}", "{\"planId\":\"x\"}", "{\"planId\":1,\"dueOn\":\"내일\"}"}) {
            api(manager, WhoCanDoWhatTest.json(post("/api/v1/work-orders"), body)).andExpect(status().isBadRequest())
                .andExpect(content().string(not(containsString("muldang."))));
        }
        api(manager, WhoCanDoWhatTest.json(post("/api/v1/work-orders"), "{\"planId\":%d,\"workerId\":%d,\"dueOn\":\"2020-01-01\"}"
            .formatted(planOf(plant), worker.id()))).andExpect(status().is(422));
    }

    private int callWith(String key) throws Exception {
        return mvc.perform(get("/api/v1/plants").header("Authorization", "Bearer " + key)).andReturn().getResponse().getStatus();
    }

    private MockHttpSession login(String loginId) throws Exception {
        return (MockHttpSession) mvc.perform(formLogin().user(loginId).password(PASSWORD)).andExpect(authenticated())
            .andReturn().getRequest().getSession();
    }
}
