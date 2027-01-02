package muldang.security;

import java.time.LocalDate;
import java.util.List;
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;

interface ApiTokenRows extends JpaRepository<ApiToken, Long> {
    /** 쓸 수 있는 API 키만. 쓰지 않는 사용자나 비밀번호를 다시 받은 사용자의 API 키는 듣지 않는다. */
    @Query("""
        select t from ApiToken t join fetch t.member m left join fetch m.department
        where t.hash = :hash and t.expiresOn >= :today and m.active = true and m.mustChangePassword = false""")
    Optional<ApiToken> usable(String hash, LocalDate today);

    List<ApiToken> findByMemberIdOrderById(long member);

    Optional<ApiToken> findByIdAndMemberId(long id, long member);
}
