import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.DigestInputStream;
import java.security.MessageDigest;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HexFormat;
import java.util.List;
import java.util.stream.Collectors;

/**
 * 새 버전의 설치 묶음을 만든다: java tools/Release.java 1.2.0
 *
 * 시험 -> jar -> 설치 묶음(tar.gz, zip) -> dist/1.2.0/. 시험을 지나지 못하면 아무것도 만들지 않는다.
 * 어디에도 올리지 않는다. 공개는 사람이 한다.
 */
public class Release {
    private static final Path JAVA_HOME = Path.of(System.getProperty("java.home"));
    private static final boolean WINDOWS = System.getProperty("os.name").startsWith("Windows");

    public static void main(String[] args) throws Exception {
        if (!Charset.defaultCharset().equals(StandardCharsets.UTF_8)) {
            // Java 17 on Windows reads this file in the system code page. Start again in UTF-8.
            List<String> again = new ArrayList<>(List.of(JAVA_HOME.resolve("bin").resolve("java").toString(),
                "-Dfile.encoding=UTF-8", "tools/Release.java"));
            again.addAll(Arrays.asList(args));
            System.exit(run(again));
        }
        try {
            release(args);
        } catch (Stop e) {
            System.err.println("오류: " + e.getMessage());
            System.exit(1);
        }
    }

    private static void release(String[] args) throws Exception {
        if (args.length != 1 || !args[0].matches("[1-9]\\d{0,2}\\.\\d{1,3}\\.\\d{1,3}")) {
            throw new Stop("버전 번호가 없거나 형식이 올바르지 않습니다. 1.2.0 형식으로 입력해 주세요. 예: java tools/Release.java 1.2.0");
        }
        String version = args[0];
        if (!Files.exists(Path.of("pom.xml")) || !Files.exists(Path.of("CHANGELOG.md"))) {
            throw new Stop("실행에 필요한 파일을 찾을 수 없습니다. pom.xml 이 있는 폴더에서 실행해 주세요.");
        }
        Path dist = Path.of("dist", version);
        if (Files.exists(dist)) {
            throw new Stop(dist + " 폴더가 이미 있습니다. 다른 버전 번호를 사용하거나 해당 폴더를 직접 삭제해 주세요.");
        }
        List<String> notes = notes(version);

        System.out.println("프로그램을 시험한 뒤 설치 묶음을 만듭니다.");
        if (run(maven("-q", "-B", "-Pbundle", "-Dmuldang.version=" + version, "clean", "package")) != 0) {
            throw new Stop("시험 또는 빌드에 실패했습니다. 새 버전의 설치 묶음을 만들지 않았습니다. 위의 오류 내용을 확인해 주세요.");
        }
        Path made = Files.createDirectories(Path.of("target", "release"));
        List<Path> files = new ArrayList<>();
        for (String kind : List.of(".tar.gz", ".zip")) {
            String name = "muldang-server-" + version + kind;
            files.add(Files.move(Path.of("target", name), made.resolve(name)));
        }
        Files.writeString(made.resolve("release.json"), json(version, notes, files));
        // 모두 갖춘 뒤에 한 번에 옮긴다. 도중에 멈추면 dist 에는 아무것도 없다
        Files.createDirectories(dist.getParent());
        Files.move(made, dist);

        System.out.println("설치 묶음을 만들었습니다. 저장 위치: " + dist);
        files.forEach(file -> System.out.println("  " + file.getFileName()));
        System.out.println("  release.json");
        System.out.println("설치 묶음을 외부에 업로드하지 않았습니다. 공개하려면 담당자가 직접 업로드해야 합니다.");
    }

    /** CHANGELOG.md 에서 「## 버전 번호」 아래의 「- 」 줄을 모은다. */
    private static List<String> notes(String version) throws IOException {
        List<String> notes = new ArrayList<>();
        boolean here = false;
        for (String line : Files.readAllLines(Path.of("CHANGELOG.md"))) {
            if (line.startsWith("## ")) {
                here = line.substring(3).strip().equals(version);
            } else if (here && line.startsWith("- ")) {
                notes.add(line.substring(2).strip());
            }
        }
        if (notes.isEmpty()) {
            throw new Stop("CHANGELOG.md 에 해당 버전의 변경 내용이 없습니다. 「## " + version + "」 제목을 추가하고, 그 아래에 각 변경 내용을 「- 」 로 시작하는 줄에 입력해 주세요.");
        }
        if (notes.size() > 20 || notes.stream().anyMatch(note -> note.length() > 200)) {
            throw new Stop("변경 내용이 너무 깁니다. 전체 내용을 20줄 이내로, 각 줄은 200자 이내로 줄여 주세요.");
        }
        return notes;
    }

    /** dist 의 release.json. 꼴은 학습용 회사가 함께 쓰는 약속 release/1 이다. needs 는 bundle/bin 과 DatabaseVersion 이 보는 판과 같다. */
    private static String json(String version, List<String> notes, List<Path> files) throws Exception {
        List<String> lines = new ArrayList<>();
        for (Path file : files) {
            lines.add("{\"name\": %s, \"bytes\": %d, \"sha256\": %s}"
                .formatted(quoted(file.getFileName().toString()), Files.size(file), quoted(sha256(file))));
        }
        return """
            {
              "v": "release/1",
              "version": %s,
              "date": %s,
              "notes": [
                %s
              ],
              "needs": [{"tool": "java", "min": "17"}, {"tool": "postgresql", "min": "15"}],
              "files": [
                %s
              ]
            }
            """.formatted(quoted(version), quoted(LocalDate.now().toString()),
            notes.stream().map(Release::quoted).collect(Collectors.joining(",\n    ")), String.join(",\n    ", lines));
    }

    private static String quoted(String text) {
        StringBuilder out = new StringBuilder("\"");
        for (char c : text.toCharArray()) {
            if (c == '"' || c == '\\') {
                out.append('\\').append(c);
            } else if (c < ' ') {
                out.append(String.format("\\u%04x", (int) c));
            } else {
                out.append(c);
            }
        }
        return out.append('"').toString();
    }

    private static String sha256(Path file) throws Exception {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        try (InputStream in = new DigestInputStream(Files.newInputStream(file), digest)) {
            in.transferTo(OutputStream.nullOutputStream());
        }
        return HexFormat.of().formatHex(digest.digest());
    }

    private static List<String> maven(String... words) {
        List<String> command = new ArrayList<>(WINDOWS ? List.of("cmd", "/c", "mvnw.cmd") : List.of("sh", "mvnw"));
        command.addAll(List.of(words));
        return command;
    }

    private static int run(List<String> command) throws IOException, InterruptedException {
        ProcessBuilder process = new ProcessBuilder(command).inheritIO();
        process.environment().put("JAVA_HOME", JAVA_HOME.toString());
        return process.start().waitFor();
    }

    /** 사람이 고치면 되는 일로 멈춘다. */
    private static final class Stop extends RuntimeException {
        Stop(String words) {
            super(words);
        }
    }
}
