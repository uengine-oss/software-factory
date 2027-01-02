package muldang.rule;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.LocalDate;
import java.util.List;
import java.util.stream.Stream;
import org.junit.jupiter.api.Test;

class RulesTest {
    private static final LocalDate TODAY = LocalDate.of(2027, 1, 4);

    @Test
    void 마지막으로_한_날에_주기를_더한_날이_다음이다() {
        CarePlan plan = new CarePlan(CareKind.WATER, 7, TODAY.minusDays(7));
        assertEquals(TODAY, plan.nextDue(TODAY));
        assertTrue(plan.isDue(TODAY));
        assertFalse(plan.isDue(TODAY.minusDays(1)));
        assertTrue(new CarePlan(CareKind.WATER, 7, null).isDue(TODAY));
    }

    @Test
    void 승인하면_다음_날짜가_밀리지만_더_늦게_한_기록은_지킨다() {
        CarePlan plan = new CarePlan(CareKind.PRUNE, 30, TODAY.minusDays(3));
        assertEquals(TODAY, plan.doneOn(TODAY).lastDone());
        assertEquals(TODAY.minusDays(3), plan.doneOn(TODAY.minusDays(5)).lastDone());
    }

    @Test
    void 주기는_1일부터_365일까지다() {
        for (int days : new int[] {0, -1, 366}) {
            assertThrows(Refused.class, () -> new CarePlan(CareKind.WATER, days, null));
        }
    }

    @Test
    void 기간별_현황은_부서마다_세고_취소한_작업은_뺀다() {
        PeriodReport report = PeriodReport.of(TODAY.minusDays(30), TODAY, List.of(
            new PeriodReport.Work("총무팀", TODAY.minusDays(9), WorkStatus.APPROVED, TODAY.minusDays(9)),
            new PeriodReport.Work("총무팀", TODAY.minusDays(8), WorkStatus.APPROVED, TODAY.minusDays(7)),
            new PeriodReport.Work("총무팀", TODAY.minusDays(1), WorkStatus.ISSUED, null),
            new PeriodReport.Work("시설팀", TODAY, WorkStatus.REPORTED, TODAY),
            new PeriodReport.Work("시설팀", TODAY, WorkStatus.CANCELLED, null)), TODAY);
        assertEquals(List.of(new PeriodReport.Line("시설팀", 1, 0, 0, 1, 0, 0L), new PeriodReport.Line("총무팀", 3, 2, 1, 0, 1, 33L)),
            report.lines());
        assertEquals(4, report.total().all());
        assertThrows(Refused.class, () -> PeriodReport.checkPeriod(TODAY, TODAY.minusDays(1)));
        assertThrows(Refused.class, () -> PeriodReport.checkPeriod(TODAY.minusYears(2), TODAY));
    }

    @Test
    void 엑셀로_여는_파일에서_사람이_적은_글은_수식이_되지_않는다() {
        String csv = new SheetCsv("이름", "수").row("=HYPERLINK(\"x\")", -3).row("\t=1+1", 1).row("@SUM", null).toString();
        assertEquals("\uFEFF이름,수\r\n\"'=HYPERLINK(\"\"x\"\")\",-3\r\n'\t=1+1,1\r\n'@SUM,\r\n", csv);
    }

    @Test
    void 짧거나_뻔한_비밀번호는_쓸_수_없다() {
        for (String bad : new String[] {null, "", "short", "aaaaaaaaaaaa", "my-gildong-1234", "가".repeat(25)}) {
            assertThrows(Refused.class, () -> Password.checked(bad, "gildong"), bad);
        }
        assertEquals("correct horse", Password.checked("correct horse", "gildong"));
    }

    /** 규칙은 프레임워크를 모른다. 그래서 서버를 켜지 않고도 읽고 시험할 수 있다. */
    @Test
    void 규칙은_자바만_쓴다() throws IOException {
        try (Stream<Path> files = Files.list(Path.of("src/main/java/muldang/rule"))) {
            for (Path file : files.toList()) {
                for (String line : Files.readAllLines(file)) {
                    assertTrue(!line.startsWith("import ") || line.startsWith("import java."), file + ": " + line);
                }
            }
        }
    }
}
