package muldang.audit;

import java.time.Clock;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.List;
import muldang.rule.Actor;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

/** 누가 언제 무엇을 바꿨는지. 바꾸는 일과 같은 트랜잭션에 적으므로 둘 중 하나만 남는 일이 없다. */
@Service
public class AuditLog {
    private static final int LONGEST_DETAIL = 1000;
    private final AuditEntries entries;
    private final Clock clock;

    AuditLog(AuditEntries entries, Clock clock) {
        this.entries = entries;
        this.clock = clock;
    }

    @Transactional(propagation = Propagation.MANDATORY)
    public void write(Actor actor, String action, String target, String detail) {
        String words = detail.length() > LONGEST_DETAIL ? detail.substring(0, LONGEST_DETAIL) : detail;
        entries.save(new AuditEntry(clock.instant(), actor.id(), actor.name(), action, target, words));
    }

    @Transactional(readOnly = true)
    public Page<AuditEntry> find(Actor by, LocalDate from, LocalDate to, String words, Pageable page) {
        by.mustBeAdmin();
        ZoneId zone = clock.getZone();
        return entries.find(from.atStartOfDay(zone).toInstant(), to.plusDays(1).atStartOfDay(zone).toInstant(), words.strip(), page);
    }

    /** 한 가지의 이력. 볼 수 있는 사람인지는 부르는 쪽이 먼저 본다. */
    @Transactional(readOnly = true)
    public List<AuditEntry> historyOf(String targetStart) {
        return entries.findByTargetStartingWithOrderById(targetStart);
    }
}
