package muldang.rule;

import java.nio.charset.StandardCharsets;
import java.util.Locale;

/** 비밀번호의 규칙. */
public final class Password {
    public static final int SHORTEST = 10;
    /** bcrypt 는 72바이트 뒤를 보지 않는다. */
    private static final int MOST_BYTES = 72;

    private Password() {
    }

    public static String checked(String password, String loginId) {
        if (password == null || password.length() < SHORTEST) {
            throw new Refused("비밀번호가 너무 짧습니다. " + SHORTEST + "자 이상으로 입력해 주세요.");
        }
        if (password.getBytes(StandardCharsets.UTF_8).length > MOST_BYTES) {
            throw new Refused("비밀번호가 너무 깁니다. 영문은 72자, 한글은 24자 이내로 줄여 주세요.");
        }
        if (password.toLowerCase(Locale.ROOT).contains(loginId.toLowerCase(Locale.ROOT))) {
            throw new Refused("비밀번호에 아이디가 포함되어 있습니다. 아이디가 포함되지 않은 비밀번호를 입력해 주세요.");
        }
        if (password.chars().distinct().count() < 4) {
            throw new Refused("같은 글자만 반복한 비밀번호는 쓸 수 없습니다. 서로 다른 글자를 섞어 주세요.");
        }
        return password;
    }
}
