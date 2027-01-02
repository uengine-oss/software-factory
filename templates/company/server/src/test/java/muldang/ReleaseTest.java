package muldang;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

/** 새 버전 명령이 만들지 말아야 할 때 만들지 않는지 본다. 빌드는 늘 실패하는 가짜로 바꿔 둔다. */
class ReleaseTest {
    @TempDir
    Path project;

    @BeforeEach
    void fakeProject() throws Exception {
        Files.createDirectories(project.resolve("tools"));
        Files.copy(Path.of("tools", "Release.java"), project.resolve("tools/Release.java"));
        Files.writeString(project.resolve("pom.xml"), "<project/>");
        Files.writeString(project.resolve("CHANGELOG.md"), "# 바뀐 점\n\n## 1.1.0\n\n- 새 기능\n\n## 1.0.0\n");
        Files.writeString(project.resolve("mvnw"), "echo fake-build\nexit 1\n");
        Files.writeString(project.resolve("mvnw.cmd"), "@echo fake-build\r\n@exit /b 1\r\n");
    }

    @Test
    void 판_번호가_틀리면_빌드하지_않는다() throws Exception {
        for (String version : List.of("", "1.1", "0.9.0", "v1.1.0", "1.1.0/../..")) {
            assertStopped(release(version), "버전 번호", false);
        }
    }

    @Test
    void 바뀐_점을_적지_않으면_빌드하지_않는다() throws Exception {
        assertStopped(release("1.0.0"), "「## 1.0.0」", false);
    }

    @Test
    void 이미_만든_버전은_덮지_않는다() throws Exception {
        Path old = Files.createDirectories(project.resolve("dist/1.1.0")).resolve("release.json");
        Files.writeString(old, "옛것");
        Result result = release("1.1.0");
        assertEquals(1, result.code);
        assertTrue(result.words.contains("이미 있습니다"), result.words);
        assertEquals("옛것", Files.readString(old));
    }

    @Test
    void 시험을_지나지_못하면_새_버전을_만들지_않는다() throws Exception {
        assertStopped(release("1.1.0"), "설치 묶음을 만들지 않았습니다", true);
    }

    @Test
    void 윈도처럼_글자_꼴이_달라도_한글로_알린다() throws Exception {
        assertStopped(release("1.0.0", "-Dfile.encoding=x-windows-949"), "「## 1.0.0」", false);
    }

    private void assertStopped(Result result, String reason, boolean built) {
        assertEquals(1, result.code, result.words);
        assertTrue(result.words.contains(reason), result.words);
        assertEquals(built, result.words.contains("fake-build"), result.words);
        assertFalse(Files.exists(project.resolve("dist")));
    }

    private Result release(String version, String... options) throws Exception {
        List<String> command = new ArrayList<>(List.of(Path.of(System.getProperty("java.home"), "bin", "java").toString()));
        command.addAll(options.length == 0 ? List.of("-Dfile.encoding=UTF-8") : List.of(options));
        command.addAll(List.of("tools/Release.java", version));
        Process process = new ProcessBuilder(command).directory(project.toFile()).redirectErrorStream(true).start();
        process.getOutputStream().close();
        String words = new String(process.getInputStream().readAllBytes(), StandardCharsets.UTF_8);
        return new Result(process.waitFor(), words);
    }

    private record Result(int code, String words) {
    }
}
