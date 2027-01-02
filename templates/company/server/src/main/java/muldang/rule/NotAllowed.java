package muldang.rule;

/** 볼 수는 있지만 이 사람이 할 수 없는 일. */
public class NotAllowed extends Refused {
    public NotAllowed(String words) {
        super(words);
    }
}
