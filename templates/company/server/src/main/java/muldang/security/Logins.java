package muldang.security;

import java.time.Clock;
import java.time.Duration;
import muldang.audit.AuditLog;
import muldang.org.Members;
import org.springframework.context.event.EventListener;
import org.springframework.security.authentication.event.AuthenticationFailureBadCredentialsEvent;
import org.springframework.security.authentication.event.InteractiveAuthenticationSuccessEvent;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.core.userdetails.UsernameNotFoundException;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/** 로그인할 사람을 찾고, 여러 번 틀리면 잠시 잠근다. */
@Service
class Logins implements UserDetailsService {
    static final int MOST_FAILURES = 5;
    static final Duration LOCKED_FOR = Duration.ofMinutes(15);

    private final Members members;
    private final AuditLog audit;
    private final Clock clock;

    Logins(Members members, AuditLog audit, Clock clock) {
        this.members = members;
        this.audit = audit;
        this.clock = clock;
    }

    @Override
    @Transactional(readOnly = true)
    public UserDetails loadUserByUsername(String loginId) {
        return members.findByLoginId(loginId).map(m -> new LoginMember(m, m.isLocked(clock.instant())))
            .orElseThrow(() -> new UsernameNotFoundException("등록되지 않은 아이디"));
    }

    @EventListener
    @Transactional
    public void failed(AuthenticationFailureBadCredentialsEvent event) {
        String loginId = event.getAuthentication().getName();
        members.countFailedLogin(loginId);
        if (members.lockIfTooMany(loginId, MOST_FAILURES, clock.instant().plus(LOCKED_FOR)) > 0) {
            members.findByLoginId(loginId).ifPresent(m ->
                audit.write(m.actor(), "로그인 잠금", loginId, "비밀번호를 " + MOST_FAILURES + "번 잘못 입력"));
        }
    }

    @EventListener
    @Transactional
    public void succeeded(InteractiveAuthenticationSuccessEvent event) {
        if (event.getAuthentication().getPrincipal() instanceof LoginMember me) {
            members.clearFailedLogins(me.actor().id());
            audit.write(me.actor(), "로그인", me.getUsername(), "");
        }
    }
}
