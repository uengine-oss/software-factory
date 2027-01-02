package muldang.security;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.Locale;
import muldang.audit.AuditLog;
import muldang.org.Member;
import muldang.org.Members;
import muldang.rule.Password;
import muldang.rule.Refused;
import muldang.rule.Role;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.context.event.ApplicationReadyEvent;
import org.springframework.context.event.EventListener;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * 첫 관리자를 정하는 일. 기본 비밀번호는 없다. 서버를 켠 사람만 아는 번호를 적어야 하므로,
 * 켜 두기만 한 서버를 다른 사람이 먼저 차지하지 못한다.
 */
@Service
public class FirstSetup {
    private static final Logger log = LoggerFactory.getLogger(FirstSetup.class);

    private final Members members;
    private final PasswordEncoder passwords;
    private final AuditLog audit;
    private final Path file;
    private volatile boolean done;
    private volatile String code;

    FirstSetup(Members members, PasswordEncoder passwords, AuditLog audit, @Value("${muldang.data-dir}") String folder) {
        this.members = members;
        this.passwords = passwords;
        this.audit = audit;
        this.file = Path.of(folder, "setup-code.txt");
    }

    /** 사용자가 한 명도 없으면 아직이다. 한 번 끝나면 다시 묻지 않는다. */
    public boolean isNeeded() {
        if (!done) {
            done = members.count() > 0;
        }
        return !done;
    }

    @EventListener(ApplicationReadyEvent.class)
    public void announce() throws IOException {
        if (isNeeded()) {
            code = PrivateFile.randomWords();
            PrivateFile.write(file, code);
            log.warn("첫 관리자를 등록해 주세요. 브라우저에서 물당번 기업용을 열고 설정 번호를 입력해 주세요. 설정 번호는 {} 파일에 있습니다.", file.toAbsolutePath().normalize());
        }
    }

    @Transactional
    public void createAdmin(String typedCode, String loginId, String name, String password) throws IOException {
        if (!isNeeded() || code == null || !same(typedCode.strip().toUpperCase(Locale.ROOT), code)) {
            throw new Refused("설정 번호가 맞지 않습니다. 서버의 " + file.getFileName() + " 파일에서 설정 번호를 확인해 주세요.");
        }
        String hash = passwords.encode(Password.checked(password, loginId));
        Member admin = members.saveAndFlush(new Member(loginId, name.strip(), hash, false, Role.ADMIN, null));
        audit.write(admin.actor(), "첫 관리자 등록", loginId, "");
        Files.deleteIfExists(file);
    }

    private static boolean same(String a, String b) {
        return MessageDigest.isEqual(a.getBytes(StandardCharsets.UTF_8), b.getBytes(StandardCharsets.UTF_8));
    }
}
