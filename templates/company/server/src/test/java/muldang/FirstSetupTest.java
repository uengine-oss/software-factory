package muldang;

import static org.hamcrest.Matchers.containsString;
import static org.hamcrest.Matchers.not;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestBuilders.formLogin;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.response.SecurityMockMvcResultMatchers.authenticated;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.flash;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.redirectedUrl;

import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.PosixFilePermissions;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.ResultActions;

/** 막 설치한 서버. 연습용 계정도 기본 비밀번호도 없고, 서버를 켠 사람만 첫 관리자를 정한다. */
@SpringBootTest(properties = "muldang.data-dir=target/setup-data")
@AutoConfigureMockMvc
class FirstSetupTest {
    private static final Path CODE = Path.of("target/setup-data/setup-code.txt");
    private static final String PASSWORD = "맑은 아침 일곱 시";

    @Autowired private MockMvc mvc;
    @Autowired private JdbcTemplate sql;

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry settings) {
        String url = TestDb.fresh();
        settings.add("spring.datasource.url", () -> url);
    }

    @Test
    void 설정_번호를_아는_사람만_첫_관리자를_한_번_정한다() throws Exception {
        assertEquals(0, sql.queryForObject("select count(*) from members", Integer.class), "빈 자료로 시작한다");
        for (String path : new String[] {"/", "/login", "/work"}) {
            mvc.perform(get(path)).andExpect(redirectedUrl("/setup"));
        }
        if (Files.getFileStore(CODE).supportsFileAttributeView("posix")) {
            assertEquals("rw-------", PosixFilePermissions.toString(Files.getPosixFilePermissions(CODE)));
        }
        String code = Files.readString(CODE).strip();

        create("AAAA-AAAA-AAAA", PASSWORD, PASSWORD).andExpect(flash().attribute("problem", containsString("설정 번호가 맞지 않습니다")));
        create(code, "짧음", "짧음").andExpect(flash().attribute("problem", containsString("10자 이상")));
        create(code, PASSWORD, PASSWORD + "!").andExpect(flash().attribute("problem", containsString("서로 다릅니다")));
        create(code, PASSWORD, PASSWORD).andExpect(redirectedUrl("/login"));

        assertFalse(Files.exists(CODE), "쓴 번호는 지운다");
        mvc.perform(get("/setup")).andExpect(redirectedUrl("/login"));
        create(code, PASSWORD, PASSWORD).andExpect(redirectedUrl("/login"));
        assertEquals(1, sql.queryForObject("select count(*) from members", Integer.class));
        mvc.perform(formLogin().user("boss").password(PASSWORD)).andExpect(authenticated().withRoles("ADMIN"));
        mvc.perform(get("/login")).andExpect(content().string(not(containsString("연습용"))));
    }

    private ResultActions create(String code, String password, String again) throws Exception {
        return mvc.perform(post("/setup").with(csrf()).param("code", code).param("loginId", "boss").param("name", "가람")
            .param("password", password).param("again", again));
    }
}
