package muldang.rule;

/** 업무 규칙에 맞지 않아 하지 않은 일. 글은 사람에게 그대로 보인다. */
public class Refused extends RuntimeException {
    public Refused(String words) {
        super(words);
    }
}
