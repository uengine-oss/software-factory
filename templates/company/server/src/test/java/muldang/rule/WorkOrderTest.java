package muldang.rule;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.LocalDate;
import org.junit.jupiter.api.Test;

/** 작업 지시 → 완료 보고 → 승인의 규칙. */
class WorkOrderTest {
    private static final LocalDate TODAY = LocalDate.of(2027, 1, 4);
    private static final long OFFICE = 1;
    private static final long FACILITY = 2;
    private static final Actor ADMIN = new Actor(1, "관리자", Role.ADMIN, null);
    private static final Actor BOSS = new Actor(2, "책임자", Role.MANAGER, OFFICE);
    private static final Actor OTHER_BOSS = new Actor(3, "다른 부서 책임자", Role.MANAGER, FACILITY);
    private static final Actor WORKER = new Actor(4, "담당자", Role.WORKER, OFFICE);
    private static final Actor COWORKER = new Actor(5, "옆 사람", Role.WORKER, OFFICE);

    private final WorkOrder issued = WorkOrder.issue(BOSS, OFFICE, WORKER, TODAY.plusDays(2), TODAY);

    @Test
    void 지시하고_보고하고_승인한다() {
        WorkOrder reported = issued.report(WORKER, TODAY, " 잎이 처짐 ", TODAY);
        assertEquals(WorkStatus.REPORTED, reported.status());
        assertEquals("잎이 처짐", reported.note());
        WorkOrder approved = reported.approve(BOSS);
        assertEquals(WorkStatus.APPROVED, approved.status());
        assertEquals(TODAY, approved.doneOn());
    }

    @Test
    void 되돌리면_이유가_남고_담당자가_다시_보고한다() {
        WorkOrder returned = issued.report(WORKER, TODAY, "", TODAY).sendBack(BOSS, "사진이 없습니다");
        assertEquals("사진이 없습니다", returned.reason());
        assertEquals(WorkStatus.REPORTED, returned.report(WORKER, TODAY, "", TODAY).status());
        assertThrows(Refused.class, () -> issued.report(WORKER, TODAY, "", TODAY).sendBack(BOSS, "  "));
    }

    @Test
    void 자기가_보고한_작업은_관리자라도_승인하지_못한다() {
        WorkOrder own = WorkOrder.issue(ADMIN, OFFICE, BOSS, TODAY, TODAY).report(BOSS, TODAY, "", TODAY);
        assertThrows(NotAllowed.class, () -> own.approve(BOSS));
        assertThrows(NotAllowed.class, () -> own.sendBack(BOSS, "이유"));
        assertEquals(WorkStatus.APPROVED, own.approve(ADMIN).status());
    }

    @Test
    void 다른_부서와_옆_사람의_작업은_보이지_않는다() {
        assertTrue(issued.visibleTo(ADMIN) && issued.visibleTo(BOSS) && issued.visibleTo(WORKER));
        assertFalse(issued.visibleTo(OTHER_BOSS) || issued.visibleTo(COWORKER));
        assertThrows(NotVisible.class, () -> issued.report(COWORKER, TODAY, "", TODAY));
        assertThrows(NotVisible.class, () -> issued.cancel(OTHER_BOSS, "이유"));
    }

    @Test
    void 담당자는_지시하거나_승인하거나_취소하지_못한다() {
        assertThrows(NotAllowed.class, () -> WorkOrder.issue(WORKER, OFFICE, WORKER, TODAY, TODAY));
        assertThrows(NotAllowed.class, () -> issued.report(WORKER, TODAY, "", TODAY).approve(WORKER));
        assertThrows(NotAllowed.class, () -> issued.cancel(WORKER, "이유"));
    }

    @Test
    void 책임자도_남의_일을_대신_보고하지_못한다() {
        assertThrows(NotAllowed.class, () -> issued.report(BOSS, TODAY, "", TODAY));
    }

    @Test
    void 다른_부서_사람에게는_지시하지_못한다() {
        assertThrows(Refused.class, () -> WorkOrder.issue(BOSS, OFFICE, OTHER_BOSS, TODAY, TODAY));
        assertThrows(NotVisible.class, () -> WorkOrder.issue(BOSS, FACILITY, OTHER_BOSS, TODAY, TODAY));
    }

    @Test
    void 지난_날을_기한으로_정하거나_오지_않은_날에_했다고_보고하지_못한다() {
        assertThrows(Refused.class, () -> WorkOrder.issue(BOSS, OFFICE, WORKER, TODAY.minusDays(1), TODAY));
        assertThrows(Refused.class, () -> WorkOrder.issue(BOSS, OFFICE, WORKER, TODAY.plusYears(2), TODAY));
        assertThrows(Refused.class, () -> issued.report(WORKER, TODAY.plusDays(1), "", TODAY));
        assertThrows(Refused.class, () -> issued.report(WORKER, TODAY.minusDays(1), "", TODAY));
    }

    @Test
    void 끝난_작업은_다시_바꾸지_못한다() {
        WorkOrder approved = issued.report(WORKER, TODAY, "", TODAY).approve(BOSS);
        WorkOrder cancelled = issued.cancel(BOSS, "화분을 옮김");
        for (WorkOrder done : new WorkOrder[] {approved, cancelled}) {
            assertThrows(Refused.class, () -> done.report(WORKER, TODAY, "", TODAY));
            assertThrows(Refused.class, () -> done.approve(BOSS));
            assertThrows(Refused.class, () -> done.cancel(BOSS, "이유"));
        }
    }

    @Test
    void 기한이_지나도_끝나지_않은_작업만_늦은_것이다() {
        assertFalse(issued.isLate(TODAY.plusDays(2)));
        assertTrue(issued.isLate(TODAY.plusDays(3)));
        assertFalse(issued.cancel(BOSS, "이유").isLate(TODAY.plusDays(3)));
    }
}
