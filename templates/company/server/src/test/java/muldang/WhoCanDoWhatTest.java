package muldang;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.redirectedUrl;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.Map;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;

/** 역할마다 화면 주소와 API 를 직접 불러 본다. 화면에 단추가 없어도 주소를 적어 부를 수 있기 때문이다. */
class WhoCanDoWhatTest extends CompanyTest {
    /** 됨: 열린다. 없음: 그런 것이 없다고 답한다(404). 안됨: 이유를 알리고 하지 않는다. */
    @ParameterizedTest(name = "{0}")
    @CsvSource(delimiter = '|', textBlock = """
        # 주소             | 관리자 | 총무 책임자 | 총무 담당자 | 시설 책임자
        /                  | 됨     | 됨          | 됨          | 됨
        /work              | 됨     | 됨          | 됨          | 됨
        /work/{작업}       | 됨     | 됨          | 됨          | 없음
        /approvals         | 됨     | 됨          | 안됨        | 됨
        /plants            | 됨     | 됨          | 됨          | 됨
        /plants/{화분}     | 됨     | 됨          | 됨          | 없음
        /plants.csv?department={총무팀} | 됨 | 됨     | 안됨        | 됨
        /report            | 됨     | 됨          | 안됨        | 됨
        /audit             | 됨     | 없음        | 없음        | 없음
        /org               | 됨     | 없음        | 없음        | 없음
        /people            | 됨     | 없음        | 없음        | 없음
        /me                | 됨     | 됨          | 됨          | 됨
        """)
    void 화면을_여는_권한(String path, String forAdmin, String forManager, String forWorker, String forOther) throws Exception {
        String address = filledIn(path, issued());
        assertEquals(forAdmin, outcome(open(admin, address).andReturn()), "관리자");
        assertEquals(forManager, outcome(open(manager, address).andReturn()), "총무 책임자");
        assertEquals(forWorker, outcome(open(worker, address).andReturn()), "총무 담당자");
        assertEquals(forOther, outcome(open(otherManager, address).andReturn()), "시설 책임자");
    }

    @ParameterizedTest(name = "{0}")
    @CsvSource(delimiter = '|', textBlock = """
        # 누르는 주소                 | 총무 담당자 | 시설 책임자
        /work                         | 안됨        | 없음
        /work/{작업}/approve          | 안됨        | 없음
        /work/{작업}/send-back        | 안됨        | 없음
        /work/{작업}/cancel           | 안됨        | 없음
        /plants                       | 안됨        | 없음
        /plants/{화분}/plans          | 안됨        | 없음
        /plants/{화분}/retire         | 안됨        | 없음
        /org/departments              | 없음        | 없음
        /org/departments/{총무팀}     | 없음        | 없음
        /org/buildings                | 없음        | 없음
        /people                       | 없음        | 없음
        /people/{사람}/place          | 없음        | 없음
        /people/{사람}/password       | 없음        | 없음
        """)
    void 권한이_없으면_눌러도_아무것도_바뀌지_않는다(String path, String forWorker, String forOther) throws Exception {
        String address = filledIn(path, reported());
        Object[] values = {"plan", planOf(plant), "worker", worker.id(), "dueOn", TODAY, "reason", "이유", "name", "새 이름", "floor", "1층",
            "building", hall.getId(), "department", office.getId(), "kind", "WATER", "everyDays", 1, "loginId", "newbie",
            "role", "ADMIN", "password", "아주 긴 새 비밀번호입니다", "active", true};
        String before = everything();
        assertEquals(forWorker, outcome(press(worker, address, values).andReturn()), "총무 담당자");
        assertEquals(forOther, outcome(press(otherManager, address, values).andReturn()), "시설 책임자");
        assertEquals(before, everything());
    }

    @Test
    void API_도_화면과_같은_권한으로_답한다() throws Exception {
        long id = reported();
        String work = "/api/v1/work-orders/" + id;
        api(manager, get(work)).andExpect(status().isOk()).andExpect(jsonPath("$.plant").value("로비 몬스테라"));
        api(otherManager, get(work)).andExpect(status().isNotFound());
        api(coworker, get(work)).andExpect(status().isNotFound());
        api(worker, post(work + "/approve")).andExpect(status().isForbidden());
        api(otherManager, post(work + "/approve")).andExpect(status().isNotFound());
        api(worker, get("/api/v1/report?from=2027-01-01&to=2027-01-31")).andExpect(status().isForbidden());
        api(otherManager, get("/api/v1/plants/" + plant.getId() + "/plans")).andExpect(status().isNotFound());
        api(worker, json(post("/api/v1/plants"), """
            {"name":"허브","buildingId":%d,"floor":"1층","departmentId":%d}""".formatted(hall.getId(), office.getId())))
            .andExpect(status().isForbidden());
        api(manager, post(work + "/approve")).andExpect(status().isOk()).andExpect(jsonPath("$.status").value("APPROVED"));
    }

    @Test
    void 다른_부서를_골라도_자기_부서만_나온다() throws Exception {
        long id = issued();
        desk.issue(otherManager, planOf(otherPlant), otherManager.id(), TODAY);
        for (String path : new String[] {"/api/v1/plants?departmentId=", "/api/v1/work-orders?departmentId="}) {
            api(manager, get(path + facility.getId())).andExpect(jsonPath("$.items.length()").value(1))
                .andExpect(jsonPath("$.items[0].department").value("총무팀"));
            api(admin, get(path + facility.getId())).andExpect(jsonPath("$.items[0].department").value("시설팀"));
        }
        api(manager, get("/api/v1/report?from=2027-01-01&to=2027-01-31&departmentId=" + facility.getId()))
            .andExpect(jsonPath("$.lines[0].department").value("총무팀")).andExpect(jsonPath("$.total.all").value(1));
        api(coworker, get("/api/v1/work-orders")).andExpect(jsonPath("$.items.length()").value(0));
        api(worker, get("/api/v1/work-orders")).andExpect(jsonPath("$.items[0].id").value(id));
    }

    @Test
    void 로그인하지_않으면_화면은_로그인으로_API_는_401_로_답한다() throws Exception {
        for (String path : new String[] {"/", "/work", "/plants.csv", "/audit", "/api/docs", "/api/openapi.json", "/actuator/env"}) {
            mvc.perform(get(path)).andExpect(redirectedUrl("/login"));
        }
        mvc.perform(get("/api/v1/plants")).andExpect(status().isUnauthorized());
        mvc.perform(get("/actuator/health")).andExpect(status().isOk());
    }

    static MockHttpServletRequestBuilder json(MockHttpServletRequestBuilder request, String body) {
        return request.contentType(MediaType.APPLICATION_JSON).content(body);
    }

    private String filledIn(String path, long work) {
        for (var e : Map.of("작업", work, "화분", plant.getId(), "총무팀", office.getId(), "사람", worker.id()).entrySet()) {
            path = path.replace("{" + e.getKey() + "}", e.getValue().toString());
        }
        return path;
    }

    private static String outcome(MvcResult result) {
        int status = result.getResponse().getStatus();
        boolean refused = status == 302 && result.getFlashMap().containsKey("problem");
        return refused ? "안됨" : status == 200 || status == 302 ? "됨" : status == 404 ? "없음" : "이상함 " + status;
    }

    /** 시험에서 견줄, 회사의 지금 모습. */
    private String everything() {
        StringBuilder all = new StringBuilder();
        for (String table : new String[] {"departments", "buildings", "members", "plants", "care_plans", "work_orders"}) {
            all.append(sql.queryForList("select * from " + table + " order by id"));
        }
        return all.toString();
    }
}
