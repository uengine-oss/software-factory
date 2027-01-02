package muldang.rule;

public enum CareKind {
    WATER("물 주기"),
    PRUNE("가지치기"),
    FERTILIZE("비료 주기"),
    REPOT("분갈이");

    private final String title;

    CareKind(String title) {
        this.title = title;
    }

    public String title() {
        return title;
    }
}
