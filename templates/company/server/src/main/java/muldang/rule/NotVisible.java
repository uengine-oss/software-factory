package muldang.rule;

/** 없거나, 이 사람에게 보이지 않는 것. 둘을 가려 말하지 않아 다른 부서에 무엇이 있는지 새지 않는다. */
public class NotVisible extends RuntimeException {
    public NotVisible() {
        super("찾는 것이 없습니다.");
    }
}
