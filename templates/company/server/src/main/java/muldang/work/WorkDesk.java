package muldang.work;

import java.time.Clock;
import java.time.LocalDate;
import java.util.Arrays;
import java.util.List;
import java.util.function.UnaryOperator;
import muldang.audit.AuditEntry;
import muldang.audit.AuditLog;
import muldang.org.Member;
import muldang.org.Members;
import muldang.plant.Plan;
import muldang.plant.PlanLine;
import muldang.plant.PlantBook;
import muldang.plant.Plans;
import muldang.rule.Actor;
import muldang.rule.NotVisible;
import muldang.rule.Refused;
import muldang.rule.Role;
import muldang.rule.WorkOrder;
import muldang.rule.WorkStatus;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/** 작업 지시 · 완료 보고 · 승인. 저장과 감사 기록을 맡고, 해도 되는지는 rule.WorkOrder 에 묻는다. */
@Service
@Transactional
public class WorkDesk {
    private final Works works;
    private final Plans plans;
    private final PlantBook book;
    private final Members members;
    private final AuditLog audit;
    private final Clock clock;

    WorkDesk(Works works, Plans plans, PlantBook book, Members members, AuditLog audit, Clock clock) {
        this.works = works;
        this.plans = plans;
        this.book = book;
        this.members = members;
        this.audit = audit;
        this.clock = clock;
    }

    // ---- 보기 ----

    /** 거르는 조건. status 가 null 이면 끝나지 않은 것, lateOnly 면 기한이 지난 것만. */
    public record Filter(Long department, WorkStatus status, boolean all, boolean lateOnly) {
        public static final Filter OPEN = new Filter(null, null, false, false);

        List<WorkStatus> statuses() {
            return status != null ? List.of(status)
                : Arrays.stream(WorkStatus.values()).filter(s -> all || s.isOpen()).toList();
        }
    }

    @Transactional(readOnly = true)
    public Page<WorkLine> find(Actor by, Filter filter, Pageable page) {
        return works.find(by.scope(filter.department()), onlyOwn(by), filter.statuses(), before(filter), page);
    }

    @Transactional(readOnly = true)
    public long count(Actor by, Filter filter) {
        return works.count(by.scope(filter.department()), onlyOwn(by), filter.statuses(), before(filter));
    }

    @Transactional(readOnly = true)
    public WorkLine get(Actor by, long id) {
        visible(by, id);
        return works.line(id).orElseThrow(NotVisible::new);
    }

    /** 이 작업에 누가 무엇을 했나. */
    @Transactional(readOnly = true)
    public List<AuditEntry> history(Actor by, long id) {
        visible(by, id);
        return audit.historyOf("작업 " + id + " ·");
    }

    /** 담당자에게는 자기 작업만 보인다. */
    private static Long onlyOwn(Actor by) {
        return by.role() == Role.WORKER ? by.id() : null;
    }

    /** 이 날보다 기한이 앞선 것만. 가리지 않을 때는 아주 먼 날이다. PostgreSQL 은 빈 날짜를 견주지 못한다. */
    private LocalDate before(Filter filter) {
        return filter.lateOnly() ? today() : LocalDate.of(9999, 12, 31);
    }

    // ---- 하기 ----

    public long issue(Actor by, long planId, Long workerId, LocalDate dueOn) {
        // 먼저 줄을 잡는다. 둘이 함께 눌러도 늦은 쪽은 앞의 지시를 보게 된다
        Plan plan = plans.lockById(planId).orElseThrow(NotVisible::new);
        PlanLine line = book.plansOf(by, plan.getPlant().getId()).stream()
            .filter(p -> p.id() == planId).findFirst().orElseThrow(NotVisible::new);
        by.mustManage(line.departmentId());
        if (line.openWorkId() != null) {
            throw new Refused("이미 지시한 작업이 있어 새로 지시할 수 없습니다. 기존 작업을 확인해 주세요. (작업 " + line.openWorkId() + ")");
        }
        Member worker = workerId == null ? plan.getWorker() : members.findById(workerId).orElse(null);
        if (worker == null || !worker.isActive()) {
            throw new Refused("「" + line.plant() + "」의 작업을 지시할 수 없습니다. 작업을 맡을 담당자를 선택해 주세요.");
        }
        WorkOrder order = WorkOrder.issue(by, line.departmentId(), worker.actor(), dueOn, today());
        Work work = works.save(new Work(plan, worker, by.id(), order));
        audit.write(by, "작업 지시", target(line.plant(), line.kind().title(), work), worker.getName() + " · 기한 " + dueOn);
        return work.getId();
    }

    /** 할 날이 된 계획 가운데 담당이 정해진 것을 한꺼번에 지시한다. 지시한 수를 돌려준다. */
    public int issueAllDue(Actor by, Long department) {
        List<PlanLine> due = book.needingWork(by, department).stream()
            .filter(p -> p.workerId() != null && by.manages(p.departmentId())).toList();
        due.forEach(p -> issue(by, p.id(), null, today()));
        return due.size();
    }

    public void report(Actor by, long id, LocalDate doneOn, String note) {
        change(by, id, "완료 보고", order -> order.report(by, doneOn, note, today()), null);
    }

    public void approve(Actor by, long id) {
        Work work = change(by, id, "작업 승인", order -> order.approve(by), by.id());
        Plan plan = work.getPlan();
        plan.change(plan.rule().doneOn(work.order().doneOn()));
    }

    public void sendBack(Actor by, long id, String reason) {
        change(by, id, "작업 되돌림", order -> order.sendBack(by, reason), by.id());
    }

    public void cancel(Actor by, long id, String reason) {
        change(by, id, "작업 취소", order -> order.cancel(by, reason), by.id());
    }

    private Work change(Actor by, long id, String action, UnaryOperator<WorkOrder> rule, Long decidedBy) {
        Work work = visible(by, id);
        WorkOrder next = rule.apply(work.order());
        work.change(next, decidedBy);
        String words = next.reason().isEmpty() ? next.note() : next.reason();
        audit.write(by, action, target(work.getPlan().getPlant().getName(), work.getPlan().getKind().title(), work),
            (next.doneOn() == null ? "" : "완료한 날 " + next.doneOn() + " ") + words);
        return work;
    }

    private Work visible(Actor by, long id) {
        return works.findById(id).filter(w -> w.order().visibleTo(by)).orElseThrow(NotVisible::new);
    }

    private static String target(String plant, String kind, Work work) {
        return "작업 " + work.getId() + " · " + plant + " " + kind;
    }

    private LocalDate today() {
        return LocalDate.now(clock);
    }
}
