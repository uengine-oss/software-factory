package muldang;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse.BodyHandlers;
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.jdbc.core.JdbcTemplate;

/** 배울 때 켜는 방식(learn). 연습용 자료는 처음 한 번만 들어가고, 비밀번호는 컴퓨터마다 다르다. */
class SampleTest {
    @TempDir
    Path folder;

    @Test
    void 처음_켤_때만_연습용_자료를_넣고_비밀번호를_로그인_화면에_보인다() throws Exception {
        String password;
        try (ConfigurableApplicationContext server = start()) {
            password = Files.readString(folder.resolve("sample-password.txt")).strip();
            String page = HttpClient.newHttpClient().send(HttpRequest.newBuilder(URI.create("http://127.0.0.1:"
                + server.getEnvironment().getProperty("local.server.port") + "/login")).build(), BodyHandlers.ofString()).body();
            assertTrue(page.contains(password) && page.contains("연습용 계정"));
            assertEquals(7, count(server, "members"));
            assertTrue(count(server, "audit_log") > count(server, "work_orders"));
            server.getBean(JdbcTemplate.class).update("insert into buildings (name) values ('내가 더한 건물')");
        }
        try (ConfigurableApplicationContext server = start()) {
            assertEquals(password, Files.readString(folder.resolve("sample-password.txt")).strip());
            assertEquals(4, count(server, "buildings"));
        }
    }

    private ConfigurableApplicationContext start() {
        return new SpringApplicationBuilder(App.class).profiles("learn").run("--server.port=0", "--muldang.data-dir=" + folder);
    }

    private static int count(ConfigurableApplicationContext server, String table) {
        return server.getBean(JdbcTemplate.class).queryForObject("select count(*) from " + table, Integer.class);
    }
}
