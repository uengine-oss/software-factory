package muldang.audit;

import java.time.Instant;
import java.util.List;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.Repository;

/** 지우거나 고치는 함수가 없는 저장소. */
interface AuditEntries extends Repository<AuditEntry, Long> {
    AuditEntry save(AuditEntry entry);

    @Query("select e from AuditEntry e where e.at >= :from and e.at < :to"
        + " and (:words = '' or lower(concat(e.actorName, ' ', e.action, ' ', e.target, ' ', e.detail)) like lower(concat('%', :words, '%')))"
        + " order by e.id desc")
    Page<AuditEntry> find(Instant from, Instant to, String words, Pageable page);

    List<AuditEntry> findByTargetStartingWithOrderById(String start);
}
