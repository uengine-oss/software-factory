package muldang;

import org.springframework.boot.diagnostics.AbstractFailureAnalyzer;
import org.springframework.boot.diagnostics.FailureAnalysis;

/** 설치한 사람이 고치면 되는 일이라 켜지 않고 멈춘다. 긴 오류 대신 이 글만 보인다. */
public class CannotStart extends RuntimeException {
    private static final long serialVersionUID = 1;

    public CannotStart(String words) {
        super(words);
    }

    /** META-INF/spring.factories 에 적어 두면 켜지 못할 때 스프링이 부른다. */
    static class Explain extends AbstractFailureAnalyzer<CannotStart> {
        @Override
        protected FailureAnalysis analyze(Throwable root, CannotStart cause) {
            return new FailureAnalysis(cause.getMessage(), null, cause);
        }
    }
}
