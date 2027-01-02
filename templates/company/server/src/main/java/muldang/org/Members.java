package muldang.org;

import java.time.Instant;
import java.util.List;
import java.util.Optional;
import muldang.rule.Role;
import org.springframework.data.jpa.repository.EntityGraph;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;

public interface Members extends JpaRepository<Member, Long> {
    @EntityGraph(attributePaths = "department")
    Optional<Member> findByLoginId(String loginId);

    @EntityGraph(attributePaths = "department")
    List<Member> findAllByOrderByName();

    /** 그 부서에서 일을 맡을 수 있는 사람. department 가 null 이면 모든 부서. */
    @EntityGraph(attributePaths = "department")
    @Query("select m from Member m where m.active = true and m.department is not null"
        + " and (:department is null or m.department.id = :department) order by m.name")
    List<Member> workersOf(Long department);

    long countByRoleAndActiveTrue(Role role);

    @Query("select m.sessionStamp from Member m where m.id = :id and m.active = true")
    Optional<Integer> activeStamp(long id);

    @Modifying
    @Query("update Member m set m.failedLogins = m.failedLogins + 1 where m.loginId = :loginId")
    void countFailedLogin(String loginId);

    @Modifying
    @Query("update Member m set m.lockedUntil = :until, m.failedLogins = 0 where m.loginId = :loginId and m.failedLogins >= :most")
    int lockIfTooMany(String loginId, int most, Instant until);

    @Modifying
    @Query("update Member m set m.failedLogins = 0, m.lockedUntil = null where m.id = :id")
    void clearFailedLogins(long id);
}
