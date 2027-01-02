package muldang.work;

import java.time.LocalDate;
import muldang.rule.CareKind;
import muldang.rule.WorkStatus;

/** 화면과 API 에 보이는 작업 한 줄. */
public record WorkLine(long id, long plantId, String plant, String building, String floor, long departmentId, String department,
                       CareKind kind, long workerId, String worker, LocalDate issuedOn, LocalDate dueOn, WorkStatus status,
                       LocalDate doneOn, String note, String reason) {
    public boolean late(LocalDate today) {
        return status.isOpen() && dueOn.isBefore(today);
    }
}
