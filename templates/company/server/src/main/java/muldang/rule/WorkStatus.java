package muldang.rule;

public enum WorkStatus {
    ISSUED("지시"),
    REPORTED("승인 대기"),
    RETURNED("되돌림"),
    APPROVED("승인"),
    CANCELLED("취소");

    private final String title;

    WorkStatus(String title) {
        this.title = title;
    }

    public String title() {
        return title;
    }

    /** 아직 끝나지 않은 작업인가. */
    public boolean isOpen() {
        return this != APPROVED && this != CANCELLED;
    }

    /** 담당자가 할 차례인가. */
    public boolean waitsForWorker() {
        return this == ISSUED || this == RETURNED;
    }
}
