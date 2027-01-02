package muldang;

import static org.hamcrest.Matchers.containsString;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.multipart;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.flash;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;

import java.nio.charset.StandardCharsets;
import muldang.org.Department;
import muldang.rule.Actor;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.test.web.servlet.ResultActions;

/** 온라인 서비스와 주고받는 plants.csv 를 화면으로 가져오고 내보낸다. 파일의 꼴은 rule.PlantsCsvTest 가 본다. */
class PlantsFileTest extends CompanyTest {
    private static final String HEADER = "name,every_days,last_watered\n";
    @Autowired
    private UserDetailsService logins;

    @Test
    void 가져온_것을_그대로_내보낸다() throws Exception {
        sql.update("delete from care_plans");
        sql.update("delete from plants");
        String file = HEADER + "\"허브, 책상 위\",2,2026-12-31\n입구 산세베리아,21,\n";
        bring(manager, office, file).andExpect(flash().attribute("done", "화분 2개를 가져왔습니다."));
        assertEquals(file, exported());
    }

    @Test
    void 틀린_줄이_하나라도_있으면_하나도_가져오지_않는다() throws Exception {
        long before = countOf("plants");
        bring(manager, office, HEADER + "허브,7,\n허브,0,\n@허브,7,\n")
            .andExpect(flash().attribute("problem", containsString("3번째 행"))).andExpect(flash().attribute("problem", containsString("4번째 행")));
        bring(manager, office, "가".repeat(100_000)).andExpect(flash().attribute("problem", containsString("너무 큽니다")));
        assertEquals(before, countOf("plants"));
    }

    @Test
    void 다른_부서에는_넣지_못하고_담당자는_가져오지_못한다() throws Exception {
        long before = countOf("plants");
        assertEquals(404, bring(manager, facility, HEADER + "허브,7,\n").andReturn().getResponse().getStatus());
        bring(worker, office, HEADER + "허브,7,\n").andExpect(flash().attribute("problem", containsString("관리 책임자만")));
        assertEquals(before, countOf("plants"));
    }

    @Test
    void 물_주기_계획이_없는_화분은_빼고_몇_개를_뺐는지_알린다() throws Exception {
        book.add(manager, "말린 꽃", hall.getId(), "1층", office.getId(), null, null);
        open(manager, "/plants").andExpect(content().string(containsString("화분 1개는 파일에 포함되지 않습니다")));
        assertEquals(HEADER + "로비 몬스테라,7,2026-12-28\n", exported());
        api(manager, get("/api/v1/plants/export")).andExpect(header().string("X-Left-Out", "1"));
    }

    @Test
    void 이백_개가_넘는_부서는_자르지_않고_내보내지_못한다고_알린다() throws Exception {
        bring(manager, office, HEADER + "허브,7,\n".repeat(200)).andExpect(flash().attributeExists("done"));
        open(manager, "/plants.csv").andExpect(flash().attribute("problem", containsString("201개가 있어 내보낼 수 없습니다")));
    }

    private String exported() throws Exception {
        return new String(open(manager, "/plants.csv").andReturn().getResponse().getContentAsByteArray(), StandardCharsets.UTF_8);
    }

    private ResultActions bring(Actor who, Department department, String file) throws Exception {
        return mvc.perform(multipart("/plants/import").file(new MockMultipartFile("file", "plants.csv", "text/csv", file.getBytes(StandardCharsets.UTF_8)))
            .param("building", hall.getId().toString()).param("floor", "1층").param("department", department.getId().toString())
            .with(user(logins.loadUserByUsername(loginIdOf(who)))).with(csrf()));
    }
}
