package muldang.rule;

import java.time.LocalDate;

/**
 * 작업 지시 하나의 흐름: 지시 → 완료 보고 → 승인. 승인하지 않으면 이유를 적어 되돌리고, 담당자가 다시 보고한다.
 * 바꾸는 일은 모두 새 WorkOrder 를 돌려준다. 저장은 부르는 쪽이 한다.
 */
public record WorkOrder(long departmentId, long workerId, LocalDate issuedOn, LocalDate dueOn, WorkStatus status,
                        LocalDate doneOn, String note, Long reportedBy, String reason) {
    public static final int LONGEST_NOTE = 500;

    public static WorkOrder issue(Actor by, long departmentId, Actor worker, LocalDate dueOn, LocalDate today) {
        by.mustManage(departmentId);
        if (!worker.belongsTo(departmentId)) {
            throw new Refused("다른 부서의 사용자에게는 작업을 지시할 수 없습니다. 해당 부서의 담당자를 선택해 주세요.");
        }
        if (dueOn.isBefore(today) || dueOn.isAfter(today.plusYears(1))) {
            throw new Refused("작업 기한이 허용 범위를 벗어났습니다. 오늘부터 1년 이내의 날짜를 선택해 주세요.");
        }
        return new WorkOrder(departmentId, worker.id(), today, dueOn, WorkStatus.ISSUED, null, "", null, "");
    }

    /** 책임자에게는 부서의 작업이, 담당자에게는 자기 작업만 보인다. */
    public boolean visibleTo(Actor who) {
        return who.manages(departmentId) || who.belongsTo(departmentId) && who.id() == workerId;
    }

    public WorkOrder report(Actor by, LocalDate day, String words, LocalDate today) {
        mustSee(by);
        if (by.id() != workerId) {
            throw new NotAllowed("해당 작업의 담당자만 완료를 보고할 수 있습니다. 작업의 담당자를 확인해 주세요.");
        }
        if (!status.waitsForWorker()) {
            throw new Refused("지금은 「" + status.title() + "」 상태여서 완료를 보고할 수 없습니다. 작업 상태를 확인해 주세요.");
        }
        if (day.isAfter(today) || day.isBefore(issuedOn)) {
            throw new Refused("완료한 날이 허용 범위를 벗어났습니다. 지시한 날(" + issuedOn + ")부터 오늘 사이의 날짜를 입력해 주세요.");
        }
        return changed(WorkStatus.REPORTED, day, limited(words), by.id(), "");
    }

    public WorkOrder approve(Actor by) {
        mustDecide(by);
        return changed(WorkStatus.APPROVED, doneOn, note, reportedBy, "");
    }

    public WorkOrder sendBack(Actor by, String why) {
        mustDecide(by);
        return changed(WorkStatus.RETURNED, null, note, null, needed(why));
    }

    public WorkOrder cancel(Actor by, String why) {
        mustSee(by);
        by.mustManage(departmentId);
        if (!status.isOpen()) {
            throw new Refused("지금은 「" + status.title() + "」 상태여서 작업을 취소할 수 없습니다. 작업 상태를 확인해 주세요.");
        }
        return changed(WorkStatus.CANCELLED, doneOn, note, reportedBy, needed(why));
    }

    public boolean isLate(LocalDate today) {
        return status.isOpen() && dueOn.isBefore(today);
    }

    /** 승인 대기인 것을, 관리하는 사람이, 자기가 보고하지 않았을 때만 정한다. */
    private void mustDecide(Actor by) {
        mustSee(by);
        by.mustManage(departmentId);
        if (status != WorkStatus.REPORTED) {
            throw new Refused("승인 대기인 작업이 아닙니다. 지금은 「" + status.title() + "」 상태입니다. 작업 상태를 확인해 주세요.");
        }
        if (reportedBy != null && reportedBy == by.id()) {
            throw new NotAllowed("직접 보고한 작업은 승인할 수 없습니다. 다른 관리 책임자나 관리자에게 승인을 요청해 주세요.");
        }
    }

    private void mustSee(Actor who) {
        if (!visibleTo(who)) {
            throw new NotVisible();
        }
    }

    private WorkOrder changed(WorkStatus next, LocalDate day, String words, Long reporter, String why) {
        return new WorkOrder(departmentId, workerId, issuedOn, dueOn, next, day, words, reporter, why);
    }

    private static String needed(String why) {
        if (why == null || why.isBlank()) {
            throw new Refused("작업을 되돌리거나 취소하는 이유를 입력해 주세요.");
        }
        return limited(why);
    }

    private static String limited(String words) {
        String text = words == null ? "" : words.strip();
        if (text.length() > LONGEST_NOTE) {
            throw new Refused(LONGEST_NOTE + "자를 초과했습니다. 입력한 내용을 줄여 주세요.");
        }
        return text;
    }
}
