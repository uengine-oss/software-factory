package muldang.rule;

import java.nio.charset.StandardCharsets;
import java.util.Locale;

/** 암호의 규칙. */
public final class Password {
    public static final int SHORTEST = 10;
    /** bcrypt 는 72바이트 뒤를 보지 않는다. */
    private static final int MOST_BYTES = 72;

    private Password() {
    }

    public static String checked(String password, String loginId) {
        if (password == null || password.length() < SHORTEST) {
            throw new Refused("암호는 " + SHORTEST + "자 이상이어야 합니다.");
        }
        if (password.getBytes(StandardCharsets.UTF_8).length > MOST_BYTES) {
            throw new Refused("암호가 너무 깁니다. 영문은 72자, 한글은 24자까지입니다.");
        }
        if (password.toLowerCase(Locale.ROOT).contains(loginId.toLowerCase(Locale.ROOT))) {
            throw new Refused("암호에 아이디를 넣을 수 없습니다.");
        }
        if (password.chars().distinct().count() < 4) {
            throw new Refused("같은 글자만 되풀이한 암호는 쓸 수 없습니다.");
        }
        return password;
    }
}
