package muldang.work;

import java.time.LocalDate;
import java.util.List;
import java.util.Optional;
import muldang.rule.PeriodReport;
import muldang.rule.WorkStatus;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;

interface Works extends JpaRepository<Work, Long> {
    String LINE = """
        select new muldang.work.WorkLine(o.id, p.id, p.name, b.name, p.floor, d.id, d.name, c.kind, w.id, w.name,
                                         o.issuedOn, o.dueOn, o.status, o.doneOn, o.note, o.reason)
        from Work o join o.plan c join c.plant p join p.building b join o.department d join o.worker w
        """;

    /** department · worker 가 null 이면 가리지 않는다. 무엇을 넣을지는 WorkDesk 가 사람을 보고 정한다. */
    @Query(LINE + """
         where (:department is null or d.id = :department)
           and (:worker is null or w.id = :worker)
           and o.status in :statuses
           and o.dueOn < :dueBefore
         order by o.dueOn, o.id""")
    Page<WorkLine> find(Long department, Long worker, List<WorkStatus> statuses, LocalDate dueBefore, Pageable page);

    @Query(LINE + " where o.id = :id")
    Optional<WorkLine> line(long id);

    @Query("""
        select count(o) from Work o
        where (:department is null or o.department.id = :department)
          and (:worker is null or o.worker.id = :worker)
          and o.status in :statuses
          and o.dueOn < :dueBefore""")
    long count(Long department, Long worker, List<WorkStatus> statuses, LocalDate dueBefore);

    @Query("""
        select new muldang.rule.PeriodReport$Work(d.name, o.dueOn, o.status, o.doneOn)
        from Work o join o.department d
        where (:department is null or d.id = :department) and o.dueOn between :from and :to""")
    List<PeriodReport.Work> dueBetween(Long department, LocalDate from, LocalDate to);

    @Query(LINE + " where (:department is null or d.id = :department) and o.dueOn between :from and :to order by o.dueOn, o.id")
    List<WorkLine> linesDueBetween(Long department, LocalDate from, LocalDate to);

    @Query("select count(o) from Work o where o.worker.id = :worker and o.openPlanId is not null")
    long countOpenOf(long worker);
}
