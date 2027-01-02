package muldang.security;

import java.util.Collection;
import java.util.List;
import muldang.org.Member;
import muldang.rule.Actor;
import muldang.rule.Role;
import org.springframework.security.core.CredentialsContainer;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.userdetails.UserDetails;

/** 로그인한 사람. 세션에 담기므로 필요한 것만 둔다. */
public final class LoginMember implements UserDetails, CredentialsContainer {
    private static final long serialVersionUID = 1;

    private final long id;
    private final String loginId;
    private final String name;
    private final Role role;
    private final Long departmentId;
    private final int stamp;
    private final boolean mustChangePassword;
    private final boolean active;
    private final boolean locked;
    private String passwordHash;

    LoginMember(Member member, boolean locked) {
        Actor actor = member.actor();
        id = actor.id();
        loginId = member.getLoginId();
        name = actor.name();
        role = actor.role();
        departmentId = actor.departmentId();
        stamp = member.getSessionStamp();
        mustChangePassword = member.isMustChangePassword();
        active = member.isActive();
        passwordHash = member.getPasswordHash();
        this.locked = locked;
    }

    public Actor actor() {
        return new Actor(id, name, role, departmentId);
    }

    int stamp() {
        return stamp;
    }

    boolean mustChangePassword() {
        return mustChangePassword;
    }

    @Override
    public Collection<? extends GrantedAuthority> getAuthorities() {
        return List.of(new SimpleGrantedAuthority("ROLE_" + role));
    }

    @Override
    public String getUsername() {
        return loginId;
    }

    @Override
    public String getPassword() {
        return passwordHash;
    }

    @Override
    public boolean isAccountNonLocked() {
        return !locked;
    }

    @Override
    public boolean isEnabled() {
        return active;
    }

    /** 확인이 끝나면 비밀번호의 흔적을 세션에 남기지 않는다. */
    @Override
    public void eraseCredentials() {
        passwordHash = null;
    }
}
