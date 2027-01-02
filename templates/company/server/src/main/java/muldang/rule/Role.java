package muldang.rule;

public enum Role {
    ADMIN("관리자"),
    MANAGER("관리 책임자"),
    WORKER("담당자");

    private final String title;

    Role(String title) {
        this.title = title;
    }

    public String title() {
        return title;
    }
}
