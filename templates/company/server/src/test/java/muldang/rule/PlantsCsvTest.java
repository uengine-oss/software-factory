package muldang.rule;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;
import java.time.LocalDate;
import java.util.Collections;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

/** 온라인 서비스와 주고받는 파일의 약속을 지킨다. */
class PlantsCsvTest {
    private static final String HEADER = "name,every_days,last_watered\n";
    private static final String EXAMPLE = HEADER + """
        창가 몬스테라,7,2026-12-29
        "허브, 책상 위",2,2026-12-31
        입구 산세베리아,21,
        """;
    private static final List<PlantEntry> PLANTS = List.of(
        new PlantEntry("창가 몬스테라", 7, LocalDate.of(2026, 12, 29)),
        new PlantEntry("허브, 책상 위", 2, LocalDate.of(2026, 12, 31)),
        new PlantEntry("입구 산세베리아", 21, null));

    @Test
    void 약속의_예시를_읽고_똑같이_쓴다() {
        assertEquals(PLANTS, read(EXAMPLE));
        assertEquals(EXAMPLE, PlantsCsv.write(PLANTS));
    }

    @Test
    void 쉼표와_큰따옴표가_든_이름도_그대로_돌아온다() {
        List<PlantEntry> plants = List.of(new PlantEntry("\"왕\" 허브, 큰 것", 3, null), new PlantEntry("\"", 3, null), new PlantEntry(" 앞뒤 빈칸 ", 3, null));
        assertTrue(PlantsCsv.write(plants).contains("\"\"\"왕\"\" 허브, 큰 것\",3,\n"));
        assertEquals(plants, read(PlantsCsv.write(plants)));
    }

    @Test
    void 윈도의_줄바꿈과_끝_줄바꿈_없는_파일과_BOM_도_읽는다() {
        assertEquals(PLANTS, read(EXAMPLE.replace("\n", "\r\n")));
        assertEquals(PLANTS, read(EXAMPLE.substring(0, EXAMPLE.length() - 1)));
        assertEquals(PLANTS, read("\uFEFF" + EXAMPLE));
    }

    @ParameterizedTest
    @CsvSource(delimiter = '|', quoteCharacter = '`', value = {
        "=합계,7,| = + - @",
        "+허브,7,| = + - @",
        "-허브,7,| = + - @",
        "@허브,7,| = + - @",
        "\"=합계\",7,| = + - @",
        ",7,| 비어",
        "허브,0,| 365",
        "허브,366,| 365",
        "허브,7.5,| 365",
        "허브,+7,| 365",
        "허브,,| 365",
        "허브,7,2027-02-30| 2027-01-05",
        "허브,7,2027/01/05| 2027-01-05",
        "허브,7,+12027-01-05| 2027-01-05",
        "허브,7| 값이 3개",
        "허브,7,,| 값이 3개",
        "\"허브,7,| 닫히지 않았",
        "\"허브\"가,7,| 다른 글자",
        "허\"브,7,| 감싸야",
    })
    void 틀린_줄은_몇_번째_줄이_왜_틀렸는지_알린다(String line, String reason) {
        String text = HEADER + "창가 몬스테라,7,\n" + line + "\n입구 산세베리아,21,\n";
        Refused bad = assertThrows(Refused.class, () -> read(text));
        assertEquals(1, bad.getMessage().lines().count());
        assertTrue(bad.getMessage().startsWith("3번째 행: "), bad.getMessage());
        assertTrue(bad.getMessage().contains(reason), bad.getMessage());
    }

    @Test
    void 틀린_줄이_여럿이면_앞의_다섯과_나머지_줄_수를_알린다() {
        Refused bad = assertThrows(Refused.class, () -> read(HEADER + "허브,0,\n".repeat(7)));
        assertEquals(6, bad.getMessage().lines().count());
        assertTrue(bad.getMessage().endsWith("오류가 있는 행이 2개 더 있습니다."));
    }

    @Test
    void 가운데_빈_줄도_틀린_줄이다() {
        Refused bad = assertThrows(Refused.class, () -> read(HEADER + "허브,7,\n\n몬스테라,7,\n"));
        assertTrue(bad.getMessage().startsWith("3번째 행: "));
    }

    @Test
    void 첫_줄이_다르면_읽지_않는다() {
        for (String text : List.of("", "\n", "이름,날,물\n허브,7,\n")) {
            Refused bad = assertThrows(Refused.class, () -> read(text));
            assertTrue(bad.getMessage().startsWith("1번째 행: "));
        }
    }

    @Test
    void 화분이_하나도_없는_파일은_읽지_않는다() {
        assertThrows(Refused.class, () -> read(HEADER));
    }

    @Test
    void 화분은_200개까지_읽고_쓴다() {
        assertEquals(200, read(HEADER + "허브,7,\n".repeat(200)).size());
        assertThrows(Refused.class, () -> read(HEADER + "허브,7,\n".repeat(201)));
        PlantEntry herb = new PlantEntry("허브", 7, null);
        PlantsCsv.write(Collections.nCopies(200, herb));
        Refused refused = assertThrows(Refused.class, () -> PlantsCsv.write(Collections.nCopies(201, herb)));
        assertTrue(refused.getMessage().contains("내보낼 수 없습니다"));
    }

    @Test
    void 이름은_40자까지이고_이모지도_한_글자다() {
        read(HEADER + "가".repeat(40) + ",7,\n");
        read(HEADER + "\uD83C\uDF35".repeat(40) + ",7,\n");
        assertThrows(Refused.class, () -> read(HEADER + "가".repeat(41) + ",7,\n"));
    }

    @Test
    void 글자_꼴이_다른_파일은_읽지_않는다() {
        byte[] other = EXAMPLE.getBytes(Charset.forName("x-windows-949"));
        assertTrue(assertThrows(Refused.class, () -> PlantsCsv.read(other)).getMessage().contains("UTF-8"));
    }

    private static List<PlantEntry> read(String text) {
        return PlantsCsv.read(text.getBytes(StandardCharsets.UTF_8));
    }
}
