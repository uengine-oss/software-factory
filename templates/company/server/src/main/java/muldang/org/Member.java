package muldang.org;

import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import java.time.Instant;
import muldang.rule.Actor;
import muldang.rule.Role;
import org.hibernate.annotations.DynamicUpdate;

/** 사용자. 지우지 않고 쓰지 못하게 한다. 지난 작업과 감사 기록에 이름이 남아야 하기 때문이다. */
@Entity
// 바뀐 칸만 적는다. 둘이 함께 서로 다른 칸을 바꿔도 한쪽이 지워지지 않는다
@DynamicUpdate
@Table(name = "members")
public class Member {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;
    private String loginId;
    private String name;
    private String passwordHash;
    @Enumerated(EnumType.STRING)
    private Role role;
    @ManyToOne(fetch = FetchType.LAZY)
    private Department department;
    private boolean active = true;
    private boolean mustChangePassword;
    private int failedLogins;
    private Instant lockedUntil;
    /** 권한이나 비밀번호가 바뀌면 1 늘린다. 번호가 다른 옛 로그인은 끊긴다. */
    private int sessionStamp;

    protected Member() {
    }

    public Member(String loginId, String name, String passwordHash, boolean mustChangePassword, Role role, Department department) {
        this.loginId = loginId;
        this.name = name;
        this.passwordHash = passwordHash;
        this.mustChangePassword = mustChangePassword;
        this.role = role;
        this.department = department;
    }

    public Actor actor() {
        return new Actor(id, name, role, department == null ? null : department.getId());
    }

    public void place(Role role, Department department, boolean active) {
        this.role = role;
        this.department = department;
        this.active = active;
        sessionStamp++;
    }

    public void changePassword(String hash, boolean mustChange) {
        passwordHash = hash;
        mustChangePassword = mustChange;
        failedLogins = 0;
        lockedUntil = null;
        sessionStamp++;
    }

    public boolean isLocked(Instant now) {
        return lockedUntil != null && lockedUntil.isAfter(now);
    }

    public Long getId() {
        return id;
    }

    public String getLoginId() {
        return loginId;
    }

    public String getName() {
        return name;
    }

    public String getPasswordHash() {
        return passwordHash;
    }

    public Role getRole() {
        return role;
    }

    public Department getDepartment() {
        return department;
    }

    public boolean isActive() {
        return active;
    }

    public boolean isMustChangePassword() {
        return mustChangePassword;
    }

    public int getSessionStamp() {
        return sessionStamp;
    }
}
