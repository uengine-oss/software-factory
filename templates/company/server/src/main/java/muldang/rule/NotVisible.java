package muldang.rule;

/** 없거나, 이 사람에게 보이지 않는 것. 둘을 가려 말하지 않아 다른 부서에 무엇이 있는지 새지 않는다. */
public class NotVisible extends RuntimeException {
    public NotVisible() {
        super("요청한 내용을 찾을 수 없습니다. 주소나 선택한 항목을 확인해 주세요.");
    }
}
