package muldang.rule;

import java.time.LocalDate;

/** 관리 계획. 며칠마다 무엇을 하는지와 마지막으로 한 날. */
public record CarePlan(CareKind kind, int everyDays, LocalDate lastDone) {
    public static final int LONGEST_DAYS = 365;

    public CarePlan {
        if (everyDays < 1 || everyDays > LONGEST_DAYS) {
            throw new Refused("주기가 올바르지 않습니다. 작업 간격을 1일부터 " + LONGEST_DAYS + "일까지로 입력해 주세요.");
        }
    }

    /** 다음에 할 날. 한 적이 없으면 오늘이 그날이다. */
    public LocalDate nextDue(LocalDate today) {
        return lastDone == null ? today : lastDone.plusDays(everyDays);
    }

    public boolean isDue(LocalDate today) {
        return !nextDue(today).isAfter(today);
    }

    /** 작업이 승인되면 그날로 옮긴다. 더 늦게 한 기록이 있으면 그대로 둔다. */
    public CarePlan doneOn(LocalDate day) {
        return lastDone != null && lastDone.isAfter(day) ? this : new CarePlan(kind, everyDays, day);
    }
}
