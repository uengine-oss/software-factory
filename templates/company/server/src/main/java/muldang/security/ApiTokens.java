package muldang.security;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.LocalDate;
import java.util.Base64;
import java.util.HexFormat;
import java.util.List;
import java.util.Optional;
import muldang.audit.AuditLog;
import muldang.org.Members;
import muldang.rule.Actor;
import muldang.rule.NotVisible;
import muldang.rule.Refused;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/** API 키를 만들고 지운다. API 키는 만들 때 한 번만 보이고, 여기에는 되돌릴 수 없는 확인값만 남는다. */
@Service
@Transactional
public class ApiTokens {
    private static final int LASTS_DAYS = 90;
    private static final int MOST = 5;

    private final ApiTokenRows tokens;
    private final Members members;
    private final AuditLog audit;
    private final Clock clock;
    private final SecureRandom random = new SecureRandom();

    ApiTokens(ApiTokenRows tokens, Members members, AuditLog audit, Clock clock) {
        this.tokens = tokens;
        this.members = members;
        this.audit = audit;
        this.clock = clock;
    }

    @Transactional(readOnly = true)
    public List<ApiToken> of(Actor by) {
        return tokens.findByMemberIdOrderById(by.id());
    }

    public String create(Actor by, String name) {
        if (tokens.findByMemberIdOrderById(by.id()).size() >= MOST) {
            throw new Refused("API 키는 " + MOST + "개까지 만들 수 있습니다. 사용하지 않는 API 키를 삭제해 주세요.");
        }
        byte[] secret = new byte[32];
        random.nextBytes(secret);
        String key = "muldang_" + Base64.getUrlEncoder().withoutPadding().encodeToString(secret);
        LocalDate today = LocalDate.now(clock);
        tokens.save(new ApiToken(members.getReferenceById(by.id()), name.strip(), hash(key), today, today.plusDays(LASTS_DAYS)));
        audit.write(by, "API 키 생성", name.strip(), LASTS_DAYS + "일 동안 사용 가능");
        return key;
    }

    public void delete(Actor by, long id) {
        ApiToken token = tokens.findByIdAndMemberId(id, by.id()).orElseThrow(NotVisible::new);
        tokens.delete(token);
        audit.write(by, "API 키 삭제", token.getName(), "");
    }

    @Transactional(readOnly = true)
    public Optional<LoginMember> ownerOf(String key) {
        return tokens.usable(hash(key), LocalDate.now(clock)).map(t -> new LoginMember(t.getMember(), false));
    }

    private static String hash(String key) {
        try {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(key.getBytes(StandardCharsets.UTF_8)));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }
}
