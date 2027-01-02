package muldang.plant;

import java.time.LocalDate;
import muldang.rule.CareKind;
import muldang.rule.CarePlan;

/** 화면과 API 에 보이는 관리 계획 한 줄. openWorkId 는 아직 끝나지 않은 작업의 번호다. */
public record PlanLine(long id, long plantId, String plant, String building, String floor, long departmentId, String department,
                       CareKind kind, int everyDays, LocalDate lastDone, Long workerId, String worker, Long openWorkId) {
    public LocalDate nextDue(LocalDate today) {
        return new CarePlan(kind, everyDays, lastDone).nextDue(today);
    }

    public boolean needsWork(LocalDate today) {
        return openWorkId == null && !nextDue(today).isAfter(today);
    }
}
